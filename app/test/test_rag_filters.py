import sys
import unittest
from pathlib import Path
from unittest.mock import patch


APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))

from mult_agents.rag.core import RAGConfig, RAGSystem


class FakeDocument:
    def __init__(self):
        self.page_content = "tenant scoped content"
        self.metadata = {
            "source": "notes.txt",
            "original_filename": "notes.txt",
            "tenant_id": "tenant-a",
            "user_id": "user-a",
        }


class FakeVectorStore:
    def __init__(self):
        self.last_expr = None

    def similarity_search(self, query: str, k: int, expr: str | None = None):
        self.last_expr = expr
        return [FakeDocument()]


class RAGFilterTest(unittest.TestCase):
    def test_search_records_passes_tenant_and_user_filter(self):
        rag = RAGSystem.__new__(RAGSystem)
        rag.config = RAGConfig(collection_name="test_collection")
        rag.vectorstore = FakeVectorStore()

        with patch("mult_agents.rag.core.utility.has_collection", return_value=True):
            records = rag.search_records("hello", tenant_id="tenant-a", user_id="user-a")

        self.assertEqual(len(records), 1)
        self.assertEqual(
            rag.vectorstore.last_expr,
            'tenant_id == "tenant-a" && user_id == "user-a"',
        )


if __name__ == "__main__":
    unittest.main()
