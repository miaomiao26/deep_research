from datetime import datetime, timezone
from pathlib import Path
from threading import Lock

from fastapi import UploadFile

from backend.schemas import KnowledgeFileResult, KnowledgeStatusResponse, KnowledgeUploadResponse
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
            filename, text = prepared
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
            results.append(self._ingest_text(rag, filename, text, tenant_id=tenant_id, user_id=user_id))

        success_count = sum(1 for item in results if item.ok)
        total_chunks = sum(item.chunks for item in results)
        return KnowledgeUploadResponse(
            uploaded_count=len(files),
            success_count=success_count,
            failed_count=len(results) - success_count,
            total_chunks=total_chunks,
            files=results,
        )

    async def _prepare_upload(self, file: UploadFile) -> tuple[str, str] | KnowledgeFileResult:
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
        return filename, text

    def _ingest_text(
        self,
        rag: RAGSystem,
        filename: str,
        text: str,
        tenant_id: str | None,
        user_id: str | None,
    ) -> KnowledgeFileResult:
        metadata = {
            "original_filename": filename,
            "tenant_id": tenant_id or "",
            "user_id": user_id or "",
            "uploaded_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            chunks = rag.ingest_text(text, source=filename, metadata=metadata)
        except Exception as exc:
            return KnowledgeFileResult(filename=filename, ok=False, error=f"入库失败: {exc}")

        return KnowledgeFileResult(filename=filename, ok=True, chunks=chunks, source=filename)
