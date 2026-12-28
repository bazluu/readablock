from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import F, Q
from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.http import FileResponse
from django.utils import timezone

from ninja import NinjaAPI, File, Form
from ninja.files import UploadedFile
from ninja.responses import Response
import json
import secrets
import os
import magic
import requests
from datetime import date

from pydantic import ValidationError

from app import schema, services, selectors, models, constants
from app.constants import ALLOWED_EXTENSIONS, CODE_TO_GOOGLE_TTS
from billing import services as billing_services
from core import models as core_models
from core import services as core_services

api = NinjaAPI()

MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_PIN_ATTEMPTS = 5

# epub and kepub are ZIP-based; python-magic reports them as application/zip or
# application/epub+zip depending on the version and file structure.
ALLOWED_MIME_TYPES = {
    ".epub": {"application/epub+zip", "application/zip"},
    ".kepub": {"application/epub+zip", "application/zip"},
    ".txt": {"text/plain"}
}


@api.post("/login/")
def login(request, data: schema.LoginSchema):
    try:
        auth_user = User.objects.get(email=data.email)
    except User.DoesNotExist:
        return Response({"message": "User not found"}, status=404)

    if auth_user.check_password(data.password):
        request.session["user_id"] = auth_user.id

        if services.requires_email_verification(auth_user.id):
            try:
                core_services.send_verification_pin(auth_user)
            except core_services.MailerSendError as error:
                # The session is still valid, so the user can retry via the
                # resend endpoint once MailerSend is reachable again.
                print(f"Failed to send verification email: {error}")

            return Response({"message": "Login successful", "email_verified": False}, status=200)

        return Response({"message": "Login successful", "email_verified": True}, status=200)

    else:
        return Response({"message": "Invalid password"}, status=401)


# @api.post("/signup/")
# def signup(request, data: schema.SignupSchema):
#     if User.objects.filter(email=data.email).exists():
#         return Response({"message": "Unable to create account"}, status=500)
#
#     try:
#         username = services.convert_email_to_username(data.email)
#     except Exception as error:
#         print(error)
#         username = data.email
#
#     try:
#         auth_user = User(username=username, email=data.email)
#         auth_user.set_password(data.password)
#         auth_user.save()
#
#         core_models.UserMeta.objects.create(user=auth_user)
#     except Exception as error:
#         print(error)
#         return Response({"message": "Unable to create account"}, status=500)
#
#     request.session["user_id"] = auth_user.id
#
#     if services.requires_email_verification(auth_user.id):
#         try:
#             core_services.send_verification_pin(auth_user)
#         except core_services.MailerSendError as error:
#             print(f"Failed to send verification email: {error}")
#
#         return Response({"message": "Login successful", "email_verified": False}, status=200)
#
#     return Response({"message": "Login successful", "email_verified": True}, status=200)


@api.post("/logout/")
def logout(request):
    request.session.flush()
    return Response({"message": "Logged out"}, status=200)


@api.get("/user")
def user(request):
    try:
        user_id = request.session["user_id"]
        user = User.objects.get(id=user_id)

        return Response(
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "is_superuser": user.is_superuser,
                "email_verified": core_models.UserMeta.objects.filter(
                    user=user, email_verified=True
                ).exists(),
            },
            status=200,
        )

    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)


@api.post("/verify-email/")
def verify_email(request, data: schema.EmailPinSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    attempts_key = f"email_pin_attempts:{user_id}"
    if cache.get(attempts_key, 0) >= MAX_PIN_ATTEMPTS:
        return Response(
            {"error": "Too many attempts. Request a new code."}, status=429
        )

    if not core_services.email_pin_matches(user_id, data.pin):
        # Bound guessing: after MAX_PIN_ATTEMPTS failures within the PIN's
        # lifetime the code is effectively locked until a resend.
        cache.set(attempts_key, cache.get(attempts_key, 0) + 1, timeout=core_services.EMAIL_PIN_TIMEOUT)
        return Response({"error": "Invalid code"}, status=400)

    cache.delete_many([f"email_pin:{user_id}", attempts_key])

    meta, _ = core_models.UserMeta.objects.get_or_create(user_id=user_id)
    meta.email_verified = True
    meta.save()

    return Response({"message": "Email verified", "email_verified": True}, status=200)


@api.post("/resend-email-pin/")
def resend_email_pin(request):
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not services.requires_email_verification(user.id):
        return Response({"error": "Email already verified"}, status=400)

    try:
        core_services.send_verification_pin(user)
    except core_services.MailerSendError as error:
        print(f"Failed to send verification email: {error}")
        return Response({"error": "Could not send verification email"}, status=502)

    return Response({"message": "Verification code sent"}, status=200)


@api.post("/update-word-goal")
def update_word_goal(request, data: schema.WordGoalSchema):
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user.id):
        return Response({"error": "Subscription required"}, status=402)

    if data.word_goal not in core_models.UserMeta.DailyWordGoal.values:
        return Response(
            {"error": f"Invalid word goal. Allowed values: {list(core_models.UserMeta.DailyWordGoal.values)}"},
            status=400,
        )

    meta, _ = core_models.UserMeta.objects.get_or_create(user=user)
    meta.daily_word_goal = data.word_goal
    meta.save()

    # Keep today's stats snapshot in sync with the new goal
    models.ReadingLog.objects.filter(user_id=user.id, date=date.today()).update(
        word_goal=data.word_goal
    )

    return Response({"message": "Word goal updated", "word_goal": data.word_goal}, status=200)


@api.get("/reading-log/today")
def reading_log_today(request):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    log = selectors.get_reading_log(user_id, date.today())
    word_count = log.word_count if log else 0
    word_goal = services.get_daily_word_goal(user_id)

    return Response(
        {"word_count": word_count, "word_goal": word_goal},
        status=200,
    )


@api.get("/languages")
def get_supported_languages(request):
    return Response({"languages": constants.SUPPORTED_LANGUAGES}, status=200)


@api.get("/supported-languages")
def supported_languages(request):
    languages = services.get_supported_languages()

    return Response({"languages": languages}, status=200)


@api.get("/library")
def library(request, sort: str = "alphabetical_asc", language: str | None = None):
    # Alphabetical is A to Z or Z to A by displayed title (title_en falls back
    # to title); author is A to Z or Z to A by author name (books without an
    # author sort first); date_added is oldest first or newest first by upload
    # timestamp.
    SORT_KEYS = {
        "alphabetical_asc": (lambda book: (book["title_en"] or book["title"]).lower(), False),
        "alphabetical_desc": (lambda book: (book["title_en"] or book["title"]).lower(), True),
        "author_asc": (lambda book: (book["author"] or "").lower(), False),
        "author_desc": (lambda book: (book["author"] or "").lower(), True),
        "date_added_asc": (lambda book: book["uploaded_at"], False),
        "date_added_desc": (lambda book: book["uploaded_at"], True),
    }

    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    if sort not in SORT_KEYS:
        return Response(
            {"error": f"Invalid sort. Allowed values: {sorted(SORT_KEYS)}"},
            status=400,
        )

    # Omitting the language returns every book the user can read; providing
    # one narrows the library to a single language.
    if language is not None and language not in constants.SUPPORTED_LANGUAGES:
        return Response(
            {
                "error": f"Invalid language. Supported languages: {', '.join(constants.SUPPORTED_LANGUAGES)}"
            },
            status=400,
        )

    response = {"library": []}

    # Per-user reading progress keyed by book id, used to show read status on
    # library cards.
    progress_map = {
        progress["book_id"]: progress["sentence_last_read"]
        for progress in models.BookProgress.objects.filter(user_id=user_id).values(
            "book_id", "sentence_last_read"
        )
    }

    # Books the user displays in the dashboard, keyed by book id.
    collected_book_ids = set(
        models.BookCollection.objects.filter(user_id=user_id).values_list("book_id", flat=True)
    )

    # Books the user has access to: their own uploads plus every public book.
    access_filter = Q(uploaded_by_id=user_id) | Q(is_public=True)
    if language is not None:
        access_filter &= Q(language=language)

    readable_books = models.Book.objects.filter(access_filter).values(
        "id", "title", "title_en", "author", "language", "sentence_count", "uploaded_at", "uploaded_by_id"
    )

    for book in readable_books:
        response["library"].append(
            {"id": book["id"], "title": book["title"], "title_en": book["title_en"], "author": book["author"], "language": book["language"], "sentence_count": book["sentence_count"], "sentence_last_read": progress_map.get(book["id"], 0), "is_owner": book["uploaded_by_id"] == user_id, "in_collection": book["id"] in collected_book_ids, "uploaded_at": str(book["uploaded_at"])}
        )

    # Each sort option carries its key function and whether the list is
    # reversed, so one sort call covers every option.
    key, reverse = SORT_KEYS[sort]
    response["library"].sort(key=key, reverse=reverse)

    return Response(response, status=200)


@api.get("/dashboard/books")
def dashboard_books(request, language: str):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    response = {"continue_reading": [], "library": []}

    # Books displayed in the dashboard are the user's collection.
    collected_book_ids = list(
        models.BookCollection.objects.filter(user_id=user_id).values_list("book_id", flat=True)
    )

    # Per-user reading progress keyed by book id, used to show read status on
    # library cards.
    progress_map = {
        progress["book_id"]: progress["sentence_last_read"]
        for progress in models.BookProgress.objects.filter(user_id=user_id).values(
            "book_id", "sentence_last_read"
        )
    }

    # Collection books available in the selected language
    for book in models.Book.objects.filter(id__in=collected_book_ids, language=language).values(
        "id", "title", "title_en", "author", "sentence_count", "uploaded_by_id"
    ):
        response["library"].append(
            {"id": book["id"], "title": book["title"], "title_en": book["title_en"], "author": book["author"], "sentence_count": book["sentence_count"], "sentence_last_read": progress_map.get(book["id"], 0), "is_owner": book["uploaded_by_id"] == user_id, "in_collection": True}
        )

    # Display library books alphabetically regardless of read state, using the
    # title the card shows (title_en falls back to title).
    response["library"].sort(key=lambda book: (book["title_en"] or book["title"]).lower())

    # Fully read books stay in the library and must not show up as
    # continue reading.
    books_in_progress = models.BookProgress.objects.filter(
        user_id=user_id, book__language=language, book_id__in=collected_book_ids
    ).exclude(sentence_last_read__gte=F("book__sentence_count")).order_by("-updated_at").values(
        "book_id", "book__title", "book__title_en", "book__author", "sentence_last_read", "book__sentence_count", "book__uploaded_by_id"
    )

    for book_progress in books_in_progress:
        if book_progress["sentence_last_read"] > 0:
            response["continue_reading"].append(
                {
                    "id": book_progress["book_id"],
                    "title": book_progress["book__title"],
                    "title_en": book_progress["book__title_en"],
                    "author": book_progress["book__author"],
                    "sentence_last_read": book_progress["sentence_last_read"],
                    "sentence_count": book_progress["book__sentence_count"],
                    "is_owner": book_progress["book__uploaded_by_id"] == user_id,
                }
            )

    return Response(response, status=200)


@api.post("/read/")
def read(request, data: schema.BookSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    access = services.verify_book_access_and_existence(data.book_id, user_id)
    if not access:
        return Response({"error": "Book not found"}, status=404)

    book_language = models.Book.objects.get(id=data.book_id).language

    # Starting the book adds it to the user's dashboard collection.
    models.BookCollection.objects.get_or_create(user_id=user_id, book_id=data.book_id)

    # Save book sentences to cache if not already loaded
    if cache.get(f"{user_id}:{data.book_id}") is None:
        all_sentences = services.cache_book_sentences(data.book_id, user_id)

    all_sentences = cache.get(f"{user_id}:{data.book_id}")

    progress = models.BookProgress.objects.filter(
        book_id=data.book_id, user_id=user_id
    ).first()
    sentence_last_read = progress.sentence_last_read if progress else 0
    sentence_furthest_read = progress.sentence_furthest_read if progress else 0

    if data.page_turn == "next":
        sentence_current = sentence_last_read + 1
    elif data.page_turn == "previous":
        # A fully read book stores sentence_last_read == sentence_count, one past
        # the last index; treat it as standing on the last sentence.
        sentence_current = max(0, min(sentence_last_read, len(all_sentences) - 1) - 1)
    else:
        sentence_current = sentence_last_read

    # Return only one sentence at a time
    if sentence_current >= len(all_sentences):
        sentence_current = len(all_sentences) - 1

    sentence = all_sentences[sentence_current]

    # Log words read only when the reader moves past the furthest sentence they
    # have read before. Re-reading earlier sentences (e.g. toggling next/previous
    # back and forth over the same two sentences) must not inflate the daily total.
    is_new_progress = sentence_current > sentence_furthest_read
    if is_new_progress:
        words = services.extract_words(sentence)
        services.record_words_read(user_id, words, book_language)
        services.update_reading_log(user_id, len(words))
        sentence_furthest_read = sentence_current

    # Reaching the last sentence marks the book as fully read: progress is saved
    # as sentence_count so completed books show 100% instead of stopping at 99%.
    sentence_progress = sentence_current
    if sentence_current == len(all_sentences) - 1:
        sentence_progress = len(all_sentences)
        sentence_furthest_read = max(sentence_furthest_read, sentence_progress)

    models.BookProgress.objects.update_or_create(
        book_id=data.book_id,
        user_id=user_id,
        defaults={
            "sentence_last_read": sentence_progress,
            "sentence_furthest_read": sentence_furthest_read,
        },
    )

    todays_log = selectors.get_reading_log(user_id, date.today())

    return Response(
        {
            "sentence": sentence,
            "language": book_language,
            "sentence_count": len(all_sentences),
            "sentence_last_read": sentence_current,
            "sentence_first": sentence_current,
            "has_previous": sentence_current > 0,
            "words_read_today": todays_log.word_count if todays_log else 0,
            "word_goal_today": services.get_daily_word_goal(user_id),
        },
        status=200
    )


@api.post("/books/mark-unread")
def mark_unread(request, data: schema.MarkUnreadSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    access = services.verify_book_access_and_existence(data.book_id, user_id)
    if not access:
        return Response({"error": "Book not found"}, status=404)

    deleted, _ = models.BookProgress.objects.filter(
        book_id=data.book_id, user_id=user_id
    ).delete()

    if deleted:
        return Response({"message": "Book marked as unread"}, status=200)

    return Response({"error": "Book not in library"}, status=404)


@api.post("/books/collection")
def add_book_to_collection(request, data: schema.BookCollectionSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    access = services.verify_book_access_and_existence(data.book_id, user_id)
    if not access:
        return Response({"error": "Book not found"}, status=404)

    _, created = models.BookCollection.objects.get_or_create(
        user_id=user_id, book_id=data.book_id
    )

    if created:
        return Response({"message": "Book added to dashboard"}, status=201)

    return Response({"message": "Book already in dashboard"}, status=200)


@api.delete("/books/collection/{book_id}")
def remove_book_from_collection(request, book_id: int):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    deleted, _ = models.BookCollection.objects.filter(
        user_id=user_id, book_id=book_id
    ).delete()

    if deleted:
        return Response({"message": "Book removed from dashboard"}, status=200)

    return Response({"error": "Book not in dashboard"}, status=404)


@api.post("/translate/")
def translate(request, data: schema.TranslationSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    try:
        translated = services.translate(data.text, data.source, data.target, data.context)

        return Response({"translated": translated}, status=200)

    except requests.HTTPError as error:
        return Response({"error": f"Google Translate API error: {str(error)}"}, status=400)

    except requests.RequestException as error:
        # Connection-level failure (DNS, timeout, TLS). Raw messages can embed
        # request details, so log them server-side and return a generic error.
        print(f"Google Translate request failed: {error}")
        return Response({"error": "Translation service unavailable"}, status=502)

    except Exception as error:
        return Response({"error": f"Translation error: {str(error)}"}, status=500)


@api.post("/books/upload-file")
def upload_book(request, data: Form[schema.BookUploadSchema], file: UploadedFile = File(...)):
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user.id):
        return Response({"error": "Subscription required"}, status=402)

    if file.size > MAX_FILE_SIZE:
        return Response({"error": "File exceeds the 50 MB size limit"}, status=400)

    if data.language not in constants.SUPPORTED_LANGUAGES:
        return Response(
            {
                "error": f"Invalid language. Supported languages: {', '.join(constants.SUPPORTED_LANGUAGES)}"
            },
            status=400,
        )

    ext = os.path.splitext(file.name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        return Response(
            {"error": f"Invalid file type. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"},
            status=400,
        )

    mime = magic.from_buffer(file.read(2048), mime=True)
    file.seek(0)
    if mime not in ALLOWED_MIME_TYPES[ext]:
        return Response({"error": "File content does not match the expected type"}, status=400)

    file_type = ext.lstrip(".")

    random_suffix = secrets.token_hex(8)
    base_name = os.path.splitext(file.name)[0]
    storage_name = f"{base_name}_{random_suffix}{ext}"

    is_public = data.is_public if user.is_superuser else False
    reading_ease_score = data.reading_ease_score if user.is_superuser else None

    book = models.Book(
        title=data.title,
        author=data.author,
        language=data.language,
        description=data.description,
        reading_ease_score=reading_ease_score,
        file_type=file_type,
        uploaded_by_id=user.id,
        is_public=is_public
    )
    try:
        # Upload to the storage bucket first; the DB row is only written
        # once the file is safely stored.
        book.file.save(storage_name, file, save=False)
    except Exception as e:
        return Response({"error": f"Failed to upload file to storage: {e}"}, status=502)

    try:
        book.save()
    except Exception:
        # DB write failed after upload: don't orphan the bucket object.
        book.file.delete(save=False)
        raise

    # The uploader's new book is displayed in their dashboard.
    models.BookCollection.objects.create(user=user, book=book)

    return Response({"id": book.id, "message": "Book uploaded successfully"}, status=201)


@api.post("/books/translate-title")
def translate_book_title(request, data: schema.TranslateTitleSchema):
    """
    Superuser helper for the batch upload form: translate a book title from
    the batch language into English. Reuses the translate service.
    """
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not user.is_superuser:
        return Response({"error": "Superuser required"}, status=403)

    if not data.text.strip():
        return Response({"error": "Text cannot be empty"}, status=400)

    try:
        translated = services.translate(data.text, data.source, "EN-GB", None)
    except ValueError as error:
        return Response({"error": str(error)}, status=400)
    except requests.HTTPError as error:
        return Response({"error": f"Google Translate API error: {str(error)}"}, status=400)
    except requests.RequestException as error:
        print(f"Google Translate request failed: {error}")
        return Response({"error": "Translation service unavailable"}, status=502)
    except Exception as error:
        return Response({"error": f"Translation error: {str(error)}"}, status=500)

    return Response({"translated": translated}, status=200)


@api.post("/books/upload-batch")
def upload_books_batch(
    request,
    language: str = Form(...),
    manifest: UploadedFile = File(...),
    files: list[UploadedFile] = File(...),
):
    """
    Superuser bulk upload: stores a JSON manifest and its book files in the
    storage bucket under {lang}/{random-id}/. No DB records are created; a
    separate pipeline picks the folders up later.
    """
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not user.is_superuser:
        return Response({"error": "Superuser required"}, status=403)

    if language not in constants.SUPPORTED_LANGUAGES:
        return Response(
            {
                "error": f"Invalid language. Supported languages: {', '.join(constants.SUPPORTED_LANGUAGES)}"
            },
            status=400
        )

    try:
        manifest_data = json.loads(manifest.read().decode("utf-8"))
        # Accept a bare array of entries or the object shape; the manifest
        # stored in the bucket always gets the object shape the pipeline
        # expects (uploaded_at, books).
        if isinstance(manifest_data, list):
            manifest_data = {"books": manifest_data}
        entries = [schema.BookBatchManifestEntry(**entry) for entry in manifest_data["books"]]
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, KeyError) as e:
        return Response({"error": f"Invalid manifest JSON: {e}"}, status=400)
    except ValidationError as e:
        return Response({"error": f"Invalid manifest entries: {e}"}, status=400)

    if not entries:
        return Response({"error": "Manifest contains no books"}, status=400)

    manifest_filenames = [entry.filename for entry in entries]
    if len(manifest_filenames) != len(set(manifest_filenames)):
        return Response({"error": "Manifest contains duplicate filenames"}, status=400)

    files_by_name = {}
    for file in files:
        if file.name in files_by_name:
            return Response({"error": f"Duplicate uploaded file: {file.name}"}, status=400)
        files_by_name[file.name] = file

    # Fail fast: validate every file before storing anything.
    valid_files = {}
    errors = []
    for name, file in files_by_name.items():
        if file.size > MAX_FILE_SIZE:
            errors.append({"filename": name, "error": "File exceeds the 50 MB size limit"})
            continue
        ext = os.path.splitext(name)[1].lower()
        if ext not in ALLOWED_EXTENSIONS:
            errors.append(
                {
                    "filename": name,
                    "error": f"Invalid file type. Allowed types: {', '.join(sorted(ALLOWED_EXTENSIONS))}",
                }
            )
            continue
        mime = magic.from_buffer(file.read(2048), mime=True)
        file.seek(0)
        if mime not in ALLOWED_MIME_TYPES[ext]:
            errors.append({"filename": name, "error": "File content does not match the expected type"})
            continue
        valid_files[name] = file

    upload_id = secrets.token_hex(8)
    prefix = f"uploads/{language}/{upload_id}"
    stored_manifest = ContentFile(
        json.dumps(
            {
                "uploaded_at": timezone.now().isoformat(),
                "books": manifest_data["books"],
            },
            ensure_ascii=False,
            indent=2
        ).encode("utf-8")
    )
    saved = []

    def abort_storage(error: Exception):
        # Infra failure mid-upload: don't leave a partial folder behind.
        for path in saved:
            default_storage.delete(path)
        return Response({"error": f"Failed to upload to storage: {error}"}, status=502)

    try:
        saved.append(default_storage.save(f"{prefix}/manifest.json", stored_manifest))
    except Exception as e:
        return abort_storage(e)

    stored = []
    warnings = []
    for name, file in valid_files.items():
        try:
            saved.append(default_storage.save(f"{prefix}/{name}", file))
            stored.append(name)
        except Exception as e:
            return abort_storage(e)

    for entry in entries:
        if entry.filename not in files_by_name:
            warnings.append(f"{entry.filename}: file not provided with the upload")
        elif entry.filename not in valid_files:
            warnings.append(f"{entry.filename}: file rejected, see errors")
    for name in valid_files:
        if name not in manifest_filenames:
            warnings.append(f"{name}: file has no manifest entry")

    if not stored:
        # Nothing was stored: remove the folder instead of leaving a
        # manifest-only husk for the pipeline.
        for path in saved:
            default_storage.delete(path)
        return Response({"errors": errors, "warnings": warnings}, status=400)

    # Flag every stored file as pending ingestion. Best-effort: if the cache
    # is down the files stay stored but their flags are missing, so the
    # pipeline skips them until they are queued manually.
    try:
        for name in stored:
            services.mark_book_to_upload(language, upload_id, name, True)
    except Exception as e:
        print(f"Failed to flag batch {language}/{upload_id} as pending: {e}")

    return Response(
        {
            "id": upload_id,
            "language": language,
            "stored": stored,
            "errors": errors,
            "warnings": warnings,
        },
        status=201
    )


@api.get("/books/upload-batches")
def list_upload_batches(request, language: str | None = None, to_upload: bool | None = None) -> dict:
    """
    Superuser view of the batch upload flags:
    {language: {folder: {filename: pending}}}, filterable by language and flag.
    """
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not user.is_superuser:
        return Response({"error": "Superuser required"}, status=403)

    print("+++++++++++++++++++++++++++++++")
    print(services.list_book_batch_upload_files())
    print("+++++++++++++++++++++++++++++++")

    batches = {}
    for language_key, folders in services.list_book_batch_upload_files(language).items():
        for upload_id, filenames in folders.items():
            for filename in filenames:
                flag = services.book_to_upload(language_key, upload_id, filename)

                if flag is None:
                    services.mark_book_to_upload(language_key, upload_id, filename, False)
                    flag = False

                if to_upload is not None and flag is not to_upload:
                    continue

                batches.setdefault(language_key, {}).setdefault(upload_id, {})[filename] = flag

    return batches


@api.post("/books/upload-batch/flag")
def set_upload_batch_flag(request, data: schema.BookBatchFlagSchema):
    """Superuser toggle of a batch book's pending flag."""
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not user.is_superuser:
        return Response({"error": "Superuser required"}, status=403)

    if not services.set_book_upload_flag(data.language, data.upload_id, data.filename, data.to_upload):
        return Response({"error": "No such flag"}, status=404)

    return Response(
        {
            "language": data.language,
            "upload_id": data.upload_id,
            "filename": data.filename,
            "to_upload": data.to_upload
        }
    )


@api.delete("/books/upload-batch/flag")
def delete_upload_batch_flag(request, data: schema.BookBatchFlagDeleteSchema):
    """Superuser removal of a batch book's pending flag."""
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not user.is_superuser:
        return Response({"error": "Superuser required"}, status=403)

    if services.book_to_upload(data.language, data.upload_id, data.filename) is None:
        return Response({"error": "No such flag"}, status=404)

    services.clear_book_upload_flag(data.language, data.upload_id, data.filename)

    return Response(
        {
            "language": data.language,
            "upload_id": data.upload_id,
            "filename": data.filename,
            "deleted": True
        }
    )


@api.post("/books/upload-content")
def upload_book_content(request, data: schema.BookUploadContentSchema):
    try:
        user = User.objects.get(id=request.session["user_id"])
    except (KeyError, User.DoesNotExist):
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user.id):
        return Response({"error": "Subscription required"}, status=402)

    if data.language not in constants.SUPPORTED_LANGUAGES:
        return Response(
            {
                "error": f"Invalid language. Supported languages: {', '.join(constants.SUPPORTED_LANGUAGES)}"
            },
            status=400
        )

    if not data.content.strip():
        return Response({"error": "Content cannot be empty"}, status=400)

    is_public = data.is_public if user.is_superuser else False
    reading_ease_score = data.reading_ease_score if user.is_superuser else None

    random_suffix = secrets.token_hex(8)
    file_name = f"{data.title}_{random_suffix}.txt"
    content_file = ContentFile(data.content.encode("utf-8"), name=file_name)

    book = models.Book(
        title=data.title,
        author=data.author,
        language=data.language,
        description=data.description,
        reading_ease_score=reading_ease_score,
        file_type="txt",
        uploaded_by_id=user.id,
        is_public=is_public
    )
    try:
        # Upload to the storage bucket first; the DB row is only written
        # once the file is safely stored.
        book.file.save(file_name, content_file, save=False)
    except Exception as e:
        return Response({"error": f"Failed to upload file to storage: {e}"}, status=502)

    try:
        book.save()
    except Exception:
        # DB write failed after upload: don't orphan the bucket object.
        book.file.delete(save=False)
        raise

    # The uploader's new book is displayed in their dashboard.
    models.BookCollection.objects.create(user=user, book=book)

    # Save book sentences to cache and store sentence count on the book
    try:
        services.cache_book_sentences(book.id, user.id)
        services.update_sentence_count(book, cache.get(f"{user.id}:{book.id}"))
    except models.Book.DoesNotExist:
        return Response({"error": "Book not found"}, status=404)

    return Response({"id": book.id, "message": "Book uploaded successfully"}, status=201)


@api.delete("/books/{book_id}")
def delete_book(request, book_id: int):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    try:
        book = models.Book.objects.get(id=book_id)
    except models.Book.DoesNotExist:
        return Response({"error": "Book not found"}, status=404)

    # Only the owner can delete their own book.
    if book.uploaded_by_id != user_id:
        return Response({"error": "Access denied"}, status=403)

    services.delete_book_by_id(book_id)

    return Response({"message": "Book deleted successfully"}, status=200)


@api.get("/books/{book_id}/download")
def download_book(request, book_id: int):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    # Only the uploader can download their own book.
    try:
        book = models.Book.objects.get(id=book_id, uploaded_by_id=user_id)
    except models.Book.DoesNotExist:
        return Response({"error": "Book not found"}, status=404)

    return FileResponse(
        book.file.open("rb"),
        as_attachment=True,
        filename=f"{book.title}.{book.file_type}"
    )


@api.post("/feedback/")
def create_feedback(request, data: schema.FeedbackSchema):
    try:
        request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    allowed_types = {choice[0] for choice in models.Feedback._meta.get_field("type").choices}

    if data.type not in allowed_types:
        return Response({"error": "Invalid feedback type"}, status=400)

    if not data.body.strip():
        return Response({"error": "Feedback message is required"}, status=400)

    models.Feedback.objects.create(type=data.type, body=data.body.strip())

    return Response({"message": "Feedback submitted successfully"}, status=201)


@api.post("/tts/")
def tts(request, data: schema.TTSSchema):
    try:
        user_id = request.session["user_id"]
    except KeyError:
        return Response({"error": "Authentication required"}, status=401)

    if not billing_services.is_entitled(user_id):
        return Response({"error": "Subscription required"}, status=402)

    language_code = CODE_TO_GOOGLE_TTS.get(data.language.upper())

    if language_code is None:
        return Response({"error": f"TTS not supported for language: {data.language}"}, status=400)

    try:
        audio_content = services.text_to_speech(data.text, language_code, data.speed)
        return Response({"audio": audio_content}, status=200)
    except ValueError as error:
        return Response({"error": str(error)}, status=400)
    except requests.RequestException as error:
        return Response({"error": f"TTS error: {str(error)}"}, status=500)
