from pydantic import BaseModel, Field


class KnowledgeFileResult(BaseModel):
    filename: str
    ok: bool
    chunks: int = 0
    source: str | None = None
    error: str | None = None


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
