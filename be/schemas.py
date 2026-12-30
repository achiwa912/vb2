import re
from datetime import UTC, datetime
from typing import ClassVar

from flask_openapi3.models.file import FileStorage
from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

from .models import LangRate, PracDir, PracStat

lang_ptn = r"[a-zA-Z]{2,3}(-[a-zA-Z]{4})?(-([a-zA-Z]{2}|[0-9]{3}))?"
MAX_LANGS = 10


def canonical_lang(tag: str) -> str:
    first, *rest = tag.split("-")
    parts = [first.lower()]
    for part in rest:
        if len(part) == 4:  # script: Hans
            parts.append(part.title())
        elif part.isalpha():  # 2-letter region: CN
            parts.append(part.upper())
        else:  # 3-digit region: 419
            parts.append(part)
    return "-".join(parts)


def normalize_lang(lang: str | None) -> str | None:
    if not lang:
        return None
    tag = lang.strip().replace("_", "-")
    if not tag:
        return None
    if not re.fullmatch(lang_ptn, tag):
        raise ValueError(f"Invalid lang code: {lang}")
    canonical = canonical_lang(tag)
    return canonical


class LangSchema(BaseModel):
    lang: str
    rate: float

    @field_validator("lang")
    @classmethod
    def validate_lang(cls, lang: str) -> str:
        retval = normalize_lang(lang)
        if not retval:
            raise ValueError("lang can't be None or ''")
        return retval

    @field_validator("rate")
    @classmethod
    def validate_rate(cls, rate: float) -> float:
        if not (rate >= 0.1 and rate <= 10):
            raise ValueError(f"rate out of range (0.1-10 was {rate})")
        return rate

    def to_langrate(self) -> LangRate:
        return LangRate(lang=self.lang, rate=self.rate)


class LangsSchema(BaseModel):
    langs: list[LangSchema] = Field(default_factory=list)

    @field_validator("langs")
    @classmethod
    def validate_langs(cls, langs: list[LangSchema]) -> list[LangSchema]:
        if not langs:
            return []
        langs_ret: list[LangSchema] = []  # row is LangSchema
        langs_set: set[str] = set()  # row is str (eg, 'ja-JP')
        for lang_rate in langs:
            if lang_rate.lang not in langs_set:
                langs_ret.append(lang_rate)
                langs_set.add(lang_rate.lang)
        if len(langs_ret) > MAX_LANGS:
            raise ValueError(f"Too many lang codes (maximum {MAX_LANGS})")
        return langs_ret


class BookSchema(BaseModel):
    id: int
    name: str
    last_edited: datetime
    wd_last_practiced: datetime | None
    dw_last_practiced: datetime | None
    user_id: int
    langrate_word: LangRate | None = None
    langrate_def: LangRate | None = None
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    @field_serializer("last_edited", "wd_last_practiced", "dw_last_practiced")
    def serialize_last_time(self, dt: datetime | None) -> datetime | None:
        if dt is None:
            return dt
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt

    @field_validator("langrate_word", "langrate_def")
    @classmethod
    def validate_langrate(cls, langrate: LangRate | None) -> LangRate | None:
        if langrate is None:
            return None
        lang = normalize_lang(langrate["lang"])
        if not lang:
            raise ValueError("lang can't be None or ''")
        if not (langrate["rate"] >= 0.1 and langrate["rate"] <= 10):
            raise ValueError(f"rate out of range (0.1-10 was {langrate["rate"]})")
        return LangRate({"lang": lang, "rate": langrate["rate"]})


class WordSchema(BaseModel):
    id: int
    word: str
    definition: str
    sample: str | None
    last_edited: datetime
    book_id: int
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    @field_serializer("last_edited")
    def serialize_last_edited(self, dt: datetime) -> datetime:
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt


class PracticeSchema(BaseModel):
    id: int | None = None
    direction: PracDir
    status: PracStat
    due_dates: int | None = None
    due_counter: int | None = None
    last_practiced: datetime | None = None
    last_edited: datetime
    user_id: int
    word_id: int
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    @field_serializer("last_edited", "last_practiced")
    def serialize_last_time(self, dt: datetime | None) -> datetime | None:
        if dt is None:
            return dt
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt


class GglAuthReq(BaseModel):
    token: str  # jwt token


class GglAuthResp(BaseModel):
    user_id: int
    # access_token: str  # migrate JWT from localStorage to HttpOnly cookie
    email: str
    name: str


class WriteBookReq(BaseModel):
    name: str
    langrate_word: LangSchema | None = None
    langrate_def: LangSchema | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, name: str) -> str:
        name_ret = name.strip()
        if not name_ret:
            raise ValueError("Name must have non-space characters")
        return name_ret


class BookResp(BaseModel):
    book: BookSchema


class ListBooksResp(BaseModel):
    books: list[BookSchema]


class BookPath(BaseModel):
    id: int


class WordPath(BaseModel):
    bid: int
    wid: int


class CreateWordReq(BaseModel):
    word: str
    definition: str
    sample: str | None = None


class PatchWordReq(BaseModel):
    word: str | None = None
    definition: str | None = None
    sample: str | None = None


class WordResp(BaseModel):
    word: WordSchema


class ListWordsResp(BaseModel):
    words: list[WordSchema]


class SyncBookReq(BaseModel):
    practices: list[PracticeSchema]
    server_cursor: str | None = None


class SyncBookResp(BaseModel):
    book: BookSchema
    words: list[WordSchema]
    practices: list[PracticeSchema]
    word_ids: list[int]  # for client to know what words are deleted
    server_cursor: str  # client just echos back as-is, thus str


class MessageResp(BaseModel):
    message: str


class ExportResp(BaseModel):
    books: list[BookSchema]
    words: list[WordSchema]
    practices: list[PracticeSchema]


class ImportCsvReq(BaseModel):
    file: FileStorage = Field(description="CSV file to import")


class ImportCsvResp(BaseModel):
    added: int
    skipped: int
    failed: int
    errors: list[tuple[int, str]]  # (line_number, word)
