import asyncio
import hashlib
import sys
import unittest
from pathlib import Path


APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from backend.service.knowledge_service import KnowledgeService


class FakeUploadFile:
    def __init__(self, filename: str, content: bytes):
        self.filename = filename
        self._content = content

    async def read(self) -> bytes:
        return self._content


class FakeRAG:
    def __init__(self):
        self.calls = []
        self.duplicate_hashes = set()

    def ingest_text(self, text: str, source: str, metadata: dict | None = None) -> int:
        self.calls.append({"text": text, "source": source, "metadata": metadata or {}})
        return 2

    def content_hash_exists(self, content_sha256: str, tenant_id: str | None = None, user_id: str | None = None) -> bool:
        return content_sha256 in self.duplicate_hashes


class TestableKnowledgeService(KnowledgeService):
    def __init__(self, rag: FakeRAG):
        super().__init__(config_path="unused")
        self.rag = rag

    def _ensure_rag(self):
        return self.rag

    def _estimate_chunks(self, text: str) -> int:
        return 1


class KnowledgeServiceTest(unittest.TestCase):
    def test_upload_txt_success(self):
        rag = FakeRAG()
        service = TestableKnowledgeService(rag)

        response = asyncio.run(
            service.upload_files(
                [FakeUploadFile("notes.txt", "hello rag".encode("utf-8"))],
                tenant_id="tenant-a",
                user_id="user-a",
            )
        )

        self.assertEqual(response.uploaded_count, 1)
        self.assertEqual(response.success_count, 1)
        self.assertEqual(response.total_chunks, 2)
        self.assertEqual(rag.calls[0]["source"], "notes.txt")
        self.assertEqual(rag.calls[0]["metadata"]["original_filename"], "notes.txt")
        self.assertEqual(rag.calls[0]["metadata"]["tenant_id"], "tenant-a")
        self.assertEqual(rag.calls[0]["metadata"]["content_sha256"], hashlib.sha256(b"hello rag").hexdigest())
        self.assertEqual(response.files[0].content_sha256, hashlib.sha256(b"hello rag").hexdigest())

    def test_upload_md_success(self):
        rag = FakeRAG()
        service = TestableKnowledgeService(rag)

        response = asyncio.run(service.upload_files([FakeUploadFile("readme.md", b"# Title")]))

        self.assertEqual(response.success_count, 1)
        self.assertEqual(response.files[0].filename, "readme.md")
        self.assertEqual(response.files[0].chunks, 2)

    def test_upload_rejects_unsupported_extension(self):
        service = TestableKnowledgeService(FakeRAG())

        response = asyncio.run(service.upload_files([FakeUploadFile("data.pdf", b"content")]))

        self.assertEqual(response.success_count, 0)
        self.assertFalse(response.files[0].ok)
        self.assertIn("不支持", response.files[0].error or "")

    def test_upload_rejects_empty_file(self):
        service = TestableKnowledgeService(FakeRAG())

        response = asyncio.run(service.upload_files([FakeUploadFile("empty.txt", b"")]))

        self.assertEqual(response.success_count, 0)
        self.assertFalse(response.files[0].ok)
        self.assertIn("为空", response.files[0].error or "")

    def test_preflight_estimates_chunks_without_ingesting(self):
        rag = FakeRAG()
        service = TestableKnowledgeService(rag)

        response = asyncio.run(service.preflight_files([FakeUploadFile("notes.txt", b"hello rag")]))

        self.assertEqual(response.file_count, 1)
        self.assertEqual(response.accepted_count, 1)
        self.assertEqual(response.rejected_count, 0)
        self.assertEqual(response.files[0].content_sha256, hashlib.sha256(b"hello rag").hexdigest())
        self.assertGreaterEqual(response.files[0].estimated_chunks, 1)
        self.assertEqual(rag.calls, [])


if __name__ == "__main__":
    unittest.main()
