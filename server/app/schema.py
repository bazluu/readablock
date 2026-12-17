import enum
from ninja import Schema


class LoginSchema(Schema):
    email: str
    password: str


class SignupSchema(Schema):
    email: str
    password: str


class BookSchema(Schema):
    book_id: int
    sentence_last_read: int = 0
    page_turn: str | None = None  # "next" or "previous"


class MarkUnreadSchema(Schema):
    book_id: int


class BookCollectionSchema(Schema):
    book_id: int


class BookUploadSchema(Schema):
    title: str
    author: str
    language: str
    is_public: bool = False
    description: str | None = None
    reading_ease_score: float | None = None


class TranslationSchema(Schema):
    text: str
    source: str
    target: str = "EN-GB"
    context: str | None = None


class TTSSchema(Schema):
    text: str
    language: str
    speed: float = 0.9


class BookUploadContentSchema(Schema):
    title: str
    author: str
    language: str
    content: str
    is_public: bool = False
    description: str | None = None
    reading_ease_score: float | None = None


class BookBatchManifestEntry(Schema):
    filename: str
    name: str
    name_eng: str
    author: str | None = None
    year: int | None = None
    description: str | None = None


class TranslateTitleSchema(Schema):
    text: str
    source: str


class BookBatchFlagSchema(Schema):
    language: str
    upload_id: str
    filename: str
    to_upload: bool


class BookBatchFlagDeleteSchema(Schema):
    language: str
    upload_id: str
    filename: str


class FeedbackSchema(Schema):
    type: str
    body: str


class WordGoalSchema(Schema):
    word_goal: int


class EmailPinSchema(Schema):
    pin: str
