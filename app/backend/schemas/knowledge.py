from pydantic import BaseModel, Field


class KnowledgeFileResult(BaseModel):
    filename: str
    ok: bool
    chunks: int = 0
    source: str | None = None
    content_sha256: str | None = None
    error: str | None = None


class KnowledgePreflightFileResult(BaseModel):
    filename: str
    ok: bool
    size_bytes: int = 0
    estimated_chunks: int = 0
    content_sha256: str | None = None
    duplicate: bool | None = None
    duplicate_check: str = "not_checked"
    error: str | None = None


class KnowledgePreflightResponse(BaseModel):
    file_count: int
    accepted_count: int
    rejected_count: int
    estimated_total_chunks: int
    files: list[KnowledgePreflightFileResult] = Field(default_factory=list)


class KnowledgeUploadResponse(BaseModel):
    uploaded_count: int
    success_count: int
    failed_count: int
    total_chunks: int
    files: list[KnowledgeFileResult] = Field(default_factory=list)


class KnowledgeStatusResponse(BaseModel):
    initialized: bool
    collection_name: str
    supported_extensions: list[str]
    max_file_size_mb: int
    chunk_size: int
    chunk_overlap: int
