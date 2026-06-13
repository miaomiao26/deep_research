import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from langchain_community.embeddings import DashScopeEmbeddings
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pymilvus import connections, utility

logger = logging.getLogger(__name__)

try:
    from langchain_milvus import Milvus as _MilvusVectorStore

    _MILVUS_BACKEND = "langchain_milvus"
except ImportError:
    from langchain_community.vectorstores import Milvus as _MilvusVectorStore

    _MILVUS_BACKEND = "langchain_community"


@dataclass(frozen=True)
class RAGConfig:
    milvus_host: str = "127.0.0.1"
    milvus_port: int = 19530
    collection_name: str = "mult_agent_knowledge"
    embedding_model: str = "text-embedding-v1"
    chunk_size: int = 500
    chunk_overlap: int = 50


class RAGSystem:
    def __init__(self, api_key: str, config: Optional[RAGConfig] = None):
        self.config = config or RAGConfig()
        self.api_key = api_key
        self.embeddings = DashScopeEmbeddings(
            model=self.config.embedding_model,
            dashscope_api_key=self.api_key,
        )
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.config.chunk_size,
            chunk_overlap=self.config.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", "。", "；", "，", "、", " ", ""],
        )
        self._connect_to_milvus()
        self.vectorstore = _MilvusVectorStore(
            embedding_function=self.embeddings,
            collection_name=self.config.collection_name,
            connection_args={"uri": f"http://{self.config.milvus_host}:{self.config.milvus_port}"},
            auto_id=True,
        )
        logger.info("RAG backend=%s | collection=%s", _MILVUS_BACKEND, self.config.collection_name)

    def _connect_to_milvus(self) -> None:
        connections.connect(
            alias="default",
            host=self.config.milvus_host,
            port=self.config.milvus_port,
        )

    @staticmethod
    def _escape_expr_value(value: str) -> str:
        return value.replace("\\", "\\\\").replace('"', '\\"')

    @classmethod
    def _metadata_expr(cls, tenant_id: str | None = None, user_id: str | None = None) -> str | None:
        parts = []
        if tenant_id:
            parts.append(f'tenant_id == "{cls._escape_expr_value(tenant_id)}"')
        if user_id:
            parts.append(f'user_id == "{cls._escape_expr_value(user_id)}"')
        return " && ".join(parts) if parts else None

    def search(self, query: str, k: int = 3, tenant_id: str | None = None, user_id: str | None = None) -> str:
        try:
            records = self.search_records(query, k=k, tenant_id=tenant_id, user_id=user_id)
            if not records:
                return "未找到相关信息。"
            lines: list[str] = ["检索到的相关信息："]
            for idx, record in enumerate(records, 1):
                lines.append(f"{idx}. {record['snippet']}")
                lines.append(f"   (来源: {record['doc_id']})")
            return "\n".join(lines)
        except Exception as exc:
            logger.error("本地知识库检索失败: %s", exc)
            return f"检索过程中发生错误: {str(exc)}"

    def search_records(
        self,
        query: str,
        k: int = 5,
        tenant_id: str | None = None,
        user_id: str | None = None,
    ) -> list[dict]:
        if not utility.has_collection(self.config.collection_name):
            return []
        expr = self._metadata_expr(tenant_id=tenant_id, user_id=user_id)
        try:
            docs = self.vectorstore.similarity_search(query, k=k, expr=expr)
        except Exception:
            if expr:
                logger.exception("Milvus filtered search failed | collection=%s | expr=%s", self.config.collection_name, expr)
                return []
            raise
        records: list[dict] = []
        for idx, doc in enumerate(docs, 1):
            metadata = doc.metadata or {}
            source = str(metadata.get("source") or "").strip()
            title = str(metadata.get("original_filename") or "").strip()
            if not title:
                title = Path(source).name if source else f"本地知识片段-{idx}"
            records.append(
                {
                    "source_id": f"LOC-{idx}",
                    "doc_id": source,
                    "title": title,
                    "snippet": doc.page_content,
                    "source_type": "local",
                    "metadata": metadata,
                }
            )
        return records

    def content_hash_exists(
        self,
        content_sha256: str,
        tenant_id: str | None = None,
        user_id: str | None = None,
    ) -> bool:
        if not content_sha256 or not utility.has_collection(self.config.collection_name):
            return False
        parts = [f'content_sha256 == "{self._escape_expr_value(content_sha256)}"']
        scope_expr = self._metadata_expr(tenant_id=tenant_id, user_id=user_id)
        if scope_expr:
            parts.append(scope_expr)
        expr = " && ".join(parts)
        try:
            collection = getattr(self.vectorstore, "col", None) or getattr(self.vectorstore, "_collection", None)
            if collection is None:
                return False
            rows = collection.query(expr=expr, output_fields=["content_sha256"], limit=1)
            return bool(rows)
        except Exception:
            logger.exception("Milvus duplicate hash check failed | collection=%s | expr=%s", self.config.collection_name, expr)
            return False

    def add_documents(self, documents: list[Document]) -> int:
        self.vectorstore.add_documents(documents)
        return len(documents)

    def ingest_text(self, text: str, source: str, metadata: Optional[dict] = None) -> int:
        base_metadata = {"source": source}
        if metadata:
            base_metadata.update(metadata)
            base_metadata["source"] = source
        docs = self.text_splitter.create_documents([text], metadatas=[base_metadata])
        return self.add_documents(docs)

    def ingest_paths(self, paths: Iterable[Path]) -> int:
        total = 0
        for path in paths:
            text = path.read_text(encoding="utf-8")
            total += self.ingest_text(text, source=str(path), metadata={"original_filename": path.name})
        return total
