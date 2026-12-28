import io
import os
import random
import string
import uuid
from collections import Counter
from datetime import date

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.db import transaction
from django.db.models import F

from ebooklib import epub, ITEM_DOCUMENT
from bs4 import BeautifulSoup
import nltk
import requests

from app import models
from app.constants import LANGUAGES
from core.models import UserMeta


def get_daily_word_goal(user_id: int) -> int:
    key = f"daily_word_goal:{user_id}"

    goal = cache.get(key)
    if goal is None:
        goal = UserMeta.objects.filter(user_id=user_id).values_list(
            "daily_word_goal", flat=True
        ).first() or 0
        cache.set(key, goal, timeout=86400)

    return goal


def get_supported_languages():
    supported = [{"name": "Latin", "code": "LA", "google_tts": None, "marc": "lat"}]
    for lang in LANGUAGES:
        if lang["code"] and lang["google_tts"]:
            supported.append(lang)

    return supported


def convert_email_to_username(email: str, length: int = 6) -> str:
    seed = email
    chars = string.ascii_lowercase + string.digits

    rng = random.Random(seed)
    random_string = "".join(rng.choices(chars, k=length))

    username = email.split("@")[0] + "#" + random_string

    return username


def requires_email_verification(user_id: int) -> bool:
    """
    Users must verify their email with a PIN after login or signup before
    continuing. Superusers are exempt, like in billing.is_entitled.
    """
    if User.objects.filter(id=user_id, is_superuser=True).exists():
        return False

    return not UserMeta.objects.filter(user_id=user_id, email_verified=True).exists()


def get_total_sentence_count(text: str) -> int:
    return len(nltk.sent_tokenize(text))


def convert_text_to_sentences(text: str) -> tuple[str]:
    return tuple(nltk.sent_tokenize(text))


def remove_html(text: str):
    soup = BeautifulSoup(text, "html.parser")
    clean_text = soup.get_text(separator=" ", strip=True)

    return clean_text


def convert_epub_to_str(file):
    with file.open("rb") as f:
        data = f.read()

    book = epub.read_epub(io.BytesIO(data))

    text = []
    for item in book.get_items():
        if item.get_type() == ITEM_DOCUMENT:
            content = item.get_content().decode("utf-8")
            text.append(content)

    full_text = "\n".join(text)

    return full_text


# Google Translate uses slightly different codes than the app's language codes
GOOGLE_TRANSLATE_CODES = {
    "ZH": "zh-CN",
    "ZH-HANS": "zh-CN",
    "ZH-HANT": "zh-TW",
    "EN-GB": "en",
    "PT-BR": "pt",
    "PT-PT": "pt",
    "NB": "no",
    "HE": "iw",
}


def to_google_translate_code(code: str | None) -> str | None:
    if not code:
        return None

    return GOOGLE_TRANSLATE_CODES.get(code.upper(), code.lower())


def translate(text: str, source: str | None, target: str, context: str | None):
    """
    Translation using Google Cloud Translation API

    Parameters:
    - text: The text to translate
    - source: Source language code (optional, auto-detect if not provided)
    - target: Target language code (default: EN-GB)
    - context: Text related to the word to be translated, in the same language
      (optional, ignored by Google Translate)

    Returns translated text
    """
    if not settings.GOOGLE_TRANSLATE_API_KEY:
        raise ValueError("Translation not configured")

    payload = {
        "q": text,
        "target": to_google_translate_code(target),
        "format": "text",
    }

    if source:
        payload["source"] = to_google_translate_code(source)

    response = requests.post(
        "https://translation.googleapis.com/language/translate/v2",
        json=payload,
        # The key goes in a header, not the URL: query strings show up in
        # proxy/access logs and in connection-error exception messages.
        headers={"X-goog-api-key": settings.GOOGLE_TRANSLATE_API_KEY},
        timeout=10,
    )

    if response.status_code != 200:
        error_detail = response.json().get("error", {}).get("message", response.reason)
        # Log the full error server-side; do not leak the API key (present in the URL) to clients.
        print(f"Google Translate error ({response.status_code}): {error_detail}")
        raise requests.HTTPError(f"Google Translate error ({response.status_code}): {error_detail}")

    return response.json()["data"]["translations"][0]["translatedText"]


def get_book_upload_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower()

    return f"books/{uuid.uuid4()}{ext}"


def book_process_key(language, upload_id, filename):
    return f"book_process:{language}:{upload_id}:{filename}"


def mark_book_to_upload(language, upload_id, filename, to_upload: bool):
    """Mark a batch book file for ingestion (True) or skip it (False).

    Called by the batch upload API for every stored file (True = pending).
    """
    cache.set(
        book_process_key(language, upload_id, filename),
        to_upload,
        timeout=None,  # flags live until the batch folder is cleared out
    )


def book_to_upload(language, upload_id, filename):
    """Return True/False for a batch book's flag, or None when none exists."""
    value = cache.get(book_process_key(language, upload_id, filename))
    return None if value is None else value is True


def clear_book_upload_flag(language, upload_id, filename):
    cache.delete(book_process_key(language, upload_id, filename))


def set_book_upload_flag(language, upload_id, filename, to_upload: bool) -> bool:
    """Change a batch book's flag (True = pending).

    The flag is created when none exists: the listing is driven by the
    bucket's file structure, so flag-less files still show up and can be
    queued manually.
    """
    cache.set(book_process_key(language, upload_id, filename), to_upload, timeout=None)

    return True


def list_book_batch_upload_files(language: str | None = None) -> dict:
    """Return {language: {upload_id: [filenames]}} for the book files stored
    in the bucket under uploads/{language}/{upload_id}/. manifest.json is not
    a book and never listed.

    Pass language to restrict to one language. Empty folders and languages
    are omitted.
    """
    try:
        languages = [language] if language else default_storage.listdir("uploads")[0]
    except FileNotFoundError:
        return {}

    batches = {}
    for key_language in sorted(languages):
        try:
            folders, _ = default_storage.listdir(f"uploads/{key_language}")
        except FileNotFoundError:
            continue

        for upload_id in sorted(folders):
            try:
                _, filenames = default_storage.listdir(f"uploads/{key_language}/{upload_id}")
            except FileNotFoundError:
                continue

            filenames = [name for name in sorted(filenames) if name != "manifest.json"]

            if filenames:
                batches.setdefault(key_language, {})[upload_id] = filenames

    return batches


def delete_book_by_id(book_id: int) -> None:
    book = models.Book.objects.get(id=book_id)

    models.BookProgress.objects.filter(book=book).delete()
    book.file.delete(save=False)
    book.delete()


def update_sentence_count(book: models.Book, sentences: tuple):
    book.sentence_count = len(sentences)
    book.save(update_fields=["sentence_count"])


def cache_book_sentences(book_id: int, user_id: int, cache_timeout: int = 1800) -> str:
    book = models.Book.objects.get(id=book_id)

    if book.file_type in ("epub", "kepub"):
        text = remove_html(convert_epub_to_str(book.file))
    else:
        with book.file.open("rb") as f:
            text = f.read().decode("utf-8")

    sentences = convert_text_to_sentences(text)

    if not book.sentence_count:
        update_sentence_count(book, sentences)

    cache.set(f"{user_id}:{book_id}", sentences, timeout=cache_timeout)

    return text


_word_tokenizer = nltk.tokenize.RegexpTokenizer(r"\w+")


def extract_words(sentence: str) -> list[str]:
    return [word.lower() for word in _word_tokenizer.tokenize(sentence)]


def record_words_read(user_id: int, words: list[str], language: str, day: date | None = None):
    """
    Record words read by a user: upsert shared Word rows, then increment per-word
    (user, word, day) counters.
    """
    if not words:
        return

    day = day or date.today()

    counts = Counter(words)

    with transaction.atomic():
        unique_words = list(counts)

        word_ids = {
            word.text: word.id
            for word in models.Word.objects.filter(language=language, text__in=unique_words)
        }

        missing_words = [word for word in unique_words if word not in word_ids]
        models.Word.objects.bulk_create(
            [models.Word(text=word, language=language) for word in missing_words],
            ignore_conflicts=True
        )

        new_word_ids = {
            word.text: word.id
            for word in models.Word.objects.filter(language=language, text__in=missing_words)
        }

        unresolved_words = [
            word for word in missing_words
            if word not in new_word_ids
        ]
        if unresolved_words:
            raise RuntimeError(f"Failed to resolve Word ids for words: {unresolved_words}")

        word_ids.update(new_word_ids)

        for word_text, count in counts.items():
            word_read, created = models.WordRead.objects.get_or_create(
                user_id=user_id,
                word_id=word_ids[word_text],
                date=day,
                defaults={"count": count},
            )
            if not created:
                models.WordRead.objects.filter(id=word_read.id).update(
                    count=F("count") + count
                )


def update_reading_log(user_id: int, words_read: int, day: date | None = None):
    """
    Increment the user's daily reading total, creating the day's ReadingLog row
    if it does not exist yet. The current word goal is written so the log row
    always reflects the goal active at the time of reading.
    """
    day = day or date.today()
    log, created = models.ReadingLog.objects.get_or_create(
        user_id=user_id,
        date=day,
        defaults={
            "word_count": words_read,
            "word_goal": get_daily_word_goal(user_id),
        }
    )
    if not created:
        models.ReadingLog.objects.filter(id=log.id).update(
            word_count=F("word_count") + words_read,
            word_goal=get_daily_word_goal(user_id),
        )


def verify_book_access_and_existence(book_id: int, user_id: int) -> bool | None:
    try:
        book = models.Book.objects.values("is_public", "uploaded_by_id").get(id=book_id)
    except models.Book.DoesNotExist:
        return None

    if book["is_public"]:
        return True

    if book["uploaded_by_id"] == user_id:
        return True

    return False


def text_to_speech(text, language_code, speed=0.9, tier="Standard", variant="A"):
    if not settings.GOOGLE_TTS_API_KEY:
        raise ValueError("TTS not configured")

    if not text or not text.strip():
        raise ValueError("Text is empty")

    payload = {
        "input": {"text": text},
        "voice": {
            "languageCode": language_code,
            "name": f"{language_code}-{tier}-{variant}",
            "ssmlGender": "NEUTRAL",
        },
        "audioConfig": {"audioEncoding": "MP3", "speakingRate": speed},
    }

    response = requests.post(
        "https://texttospeech.googleapis.com/v1/text:synthesize",
        headers={"X-goog-api-key": settings.GOOGLE_TTS_API_KEY},
        json=payload,
        timeout=10,
    )

    if response.status_code != 200:
        error_detail = response.json().get("error", {}).get("message", response.reason)
        # Log the full error server-side; do not leak the API key (present in the URL) to clients.
        print(f"Google TTS error ({response.status_code}): {error_detail}")
        raise requests.HTTPError(f"Google TTS error ({response.status_code}): {error_detail}")

    return response.json().get("audioContent", "")
