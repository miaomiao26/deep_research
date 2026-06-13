from datetime import datetime, timezone
import hashlib
from pathlib import Path
from threading import Lock

from fastapi import UploadFile
from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.schemas import (
    KnowledgeFileResult,
    KnowledgePreflightFileResult,
    KnowledgePreflightResponse,
    KnowledgeStatusResponse,
    KnowledgeUploadResponse,
)
from mult_agents.config import AppConfig
from mult_agents.rag import RAGConfig, RAGSystem
from mult_agents.tools import get_rag_system, init_rag_system


SUPPORTED_EXTENSIONS = {".md", ".markdown", ".txt"}
MAX_FILE_BYTES = 5 * 1024 * 1024


class KnowledgeService:
    def __init__(self, config_path: str):
        self._config_path = config_path
        self._lock = Lock()
        self._config: AppConfig | None = None
        self._rag_config: RAGConfig | None = None

    def _load_config(self) -> AppConfig:
        if self._config is None:
            self._config = AppConfig.from_file(self._config_path)
        return self._config

    def _build_rag_config(self, config: AppConfig) -> RAGConfig:
        return RAGConfig(
            milvus_host=config.milvus_host,
            milvus_port=config.milvus_port,
            collection_name=config.milvus_collection,
        )

    def _ensure_rag(self) -> RAGSystem:
        rag = get_rag_system()
        if rag is not None:
            self._rag_config = rag.config
            return rag
        with self._lock:
            rag = get_rag_system()
            if rag is not None:
                self._rag_config = rag.config
                return rag
            config = self._load_config()
            rag_config = self._build_rag_config(config)
            init_rag_system(api_key=config.api_key, config=rag_config)
            rag = get_rag_system()
            if rag is None:
                raise RuntimeError("RAG 初始化失败，请检查 DASHSCOPE_API_KEY 和 Milvus 服务状态。")
            self._rag_config = rag_config
            return rag

    def status(self) -> KnowledgeStatusResponse:
        config = self._load_config()
        rag = get_rag_system()
        rag_config = rag.config if rag is not None else self._rag_config or self._build_rag_config(config)
        return KnowledgeStatusResponse(
            initialized=rag is not None,
            collection_name=rag_config.collection_name,
            supported_extensions=sorted(SUPPORTED_EXTENSIONS),
            max_file_size_mb=MAX_FILE_BYTES // (1024 * 1024),
            chunk_size=rag_config.chunk_size,
            chunk_overlap=rag_config.chunk_overlap,
        )

    async def upload_files(
        self,
        files: list[UploadFile],
        tenant_id: str | None = None,
        user_id: str | None = None,
    ) -> KnowledgeUploadResponse:
        rag: RAGSystem | None = None
        results: list[KnowledgeFileResult] = []

        for file in files:
            prepared = await self._prepare_upload(file)
            if isinstance(prepared, KnowledgeFileResult):
                results.append(prepared)
                continue
            filename, text, content_sha256 = prepared
            if rag is None:
                try:
                    rag = self._ensure_rag()
                except Exception as exc:
                    results.append(
                        KnowledgeFileResult(
                            filename=file.filename or "unknown",
                            ok=False,
                            error=str(exc),
                        )
                    )
                    continue
            results.append(
                self._ingest_text(
                    rag,
                    filename,
                    text,
                    content_sha256=content_sha256,
                    tenant_id=tenant_id,
                    user_id=user_id,
                )
            )

        success_count = sum(1 for item in results if item.ok)
        total_chunks = sum(item.chunks for item in results)
        return KnowledgeUploadResponse(
            uploaded_count=len(files),
            success_count=success_count,
            failed_count=len(results) - success_count,
            total_chunks=total_chunks,
            files=results,
        )

    async def preflight_files(
        self,
        files: list[UploadFile],
        tenant_id: str | None = None,
        user_id: str | None = None,
        check_duplicates: bool = True,
    ) -> KnowledgePreflightResponse:
        rag = get_rag_system() if check_duplicates else None
        results: list[KnowledgePreflightFileResult] = []
        for file in files:
            prepared = await self._prepare_upload(file)
            if isinstance(prepared, KnowledgeFileResult):
                results.append(
                    KnowledgePreflightFileResult(
                        filename=prepared.filename,
                        ok=False,
                        error=prepared.error,
                    )
                )
                continue

            filename, text, content_sha256 = prepared
            duplicate: bool | None = None
            duplicate_check = "not_initialized"
            if rag is not None:
                try:
                    duplicate = rag.content_hash_exists(
                        content_sha256,
                        tenant_id=tenant_id,
                        user_id=user_id,
                    )
                    duplicate_check = "checked"
                except Exception as exc:
                    duplicate_check = f"failed: {exc}"
            results.append(
                KnowledgePreflightFileResult(
                    filename=filename,
                    ok=True,
                    size_bytes=len(text.encode("utf-8")),
                    estimated_chunks=self._estimate_chunks(text),
                    content_sha256=content_sha256,
                    duplicate=duplicate,
                    duplicate_check=duplicate_check,
                )
            )

        accepted_count = sum(1 for item in results if item.ok)
        return KnowledgePreflightResponse(
            file_count=len(files),
            accepted_count=accepted_count,
            rejected_count=len(results) - accepted_count,
            estimated_total_chunks=sum(item.estimated_chunks for item in results),
            files=results,
        )

    async def _prepare_upload(self, file: UploadFile) -> tuple[str, str, str] | KnowledgeFileResult:
        filename = Path(file.filename or "unknown").name
        extension = Path(filename).suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            return KnowledgeFileResult(filename=filename, ok=False, error=f"不支持的文件类型: {extension or '无扩展名'}")

        content = await file.read()
        if len(content) > MAX_FILE_BYTES:
            return KnowledgeFileResult(filename=filename, ok=False, error="文件超过 5MB 限制")
        if not content:
            return KnowledgeFileResult(filename=filename, ok=False, error="文件内容为空")

        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError:
            return KnowledgeFileResult(filename=filename, ok=False, error="文件必须使用 UTF-8 编码")
        if not text.strip():
            return KnowledgeFileResult(filename=filename, ok=False, error="文件内容为空")
        content_sha256 = hashlib.sha256(content).hexdigest()
        return filename, text, content_sha256

    def _estimate_chunks(self, text: str) -> int:
        config = self._rag_config or self._build_rag_config(self._load_config())
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=config.chunk_size,
            chunk_overlap=config.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", "。", "；", "，", "、", " ", ""],
        )
        return len(splitter.split_text(text))

    def _ingest_text(
        self,
        rag: RAGSystem,
        filename: str,
        text: str,
        content_sha256: str,
        tenant_id: str | None,
        user_id: str | None,
    ) -> KnowledgeFileResult:
        metadata = {
            "original_filename": filename,
            "content_sha256": content_sha256,
            "tenant_id": tenant_id or "",
            "user_id": user_id or "",
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            chunks = rag.ingest_text(text, source=filename, metadata=metadata)
        except Exception as exc:
            return KnowledgeFileResult(filename=filename, ok=False, error=f"入库失败: {exc}")

        return KnowledgeFileResult(filename=filename, ok=True, chunks=chunks, source=filename, content_sha256=content_sha256)
