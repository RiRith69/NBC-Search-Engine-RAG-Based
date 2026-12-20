from typing import Literal
from urllib.parse import urlsplit

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StrictInt,
    field_validator,
    model_validator,
)

from .core.config import Mode


class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    top_k: StrictInt = Field(default=5, ge=1, le=50)

    @field_validator("query")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("A question is required.")
        return value


class Passage(BaseModel):
    # Only these explicitly named fields may leave the retrieval service.
    model_config = ConfigDict(extra="ignore", allow_inf_nan=False)
    chunk_text: str
    chunk_id: str | StrictInt | None = None
    document_id: str | StrictInt | None = None
    document_title: str | None = None
    prakas_no: str | None = None
    page_number: StrictInt | str | None = None
    source_filename: str | None = None
    source_url: str | None = None
    rrf_score: FiniteFloat | None = None

    @field_validator("source_url")
    @classmethod
    def verified_host(cls, value: str | None) -> str | None:
        if value is not None:
            parsed = urlsplit(value)
            if parsed.scheme != "https" or parsed.netloc.lower() not in {
                "nbc.gov.kh",
                "www.nbc.gov.kh",
                "web.nbc.gov.kh",
            }:
                return None
        return value

    @model_validator(mode="after")
    def validate_passage(self):
        if not self.chunk_text.strip():
            raise ValueError("Source text is required.")
        if not any(
            str(v).strip()
            for v in (
                self.document_id,
                self.document_title,
                self.source_filename,
                self.chunk_id,
            )
            if v is not None
        ):
            raise ValueError("Missing source reference.")
        return self


class Result(Passage):
    rank: StrictInt = Field(ge=1)


class SearchResponse(BaseModel):
    query: str
    mode: Mode
    results: list[Result]
    total_results: int


class Health(BaseModel):
    api: Literal["ok"] = "ok"
    mode: Mode
    database: Literal["not_used", "unconfigured", "unavailable", "connected"]
    pgvector: bool | None
    search_available: bool
    indexed_passages: int | None = None
