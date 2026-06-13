import importlib.util
import sys
import unittest
from pathlib import Path


APP_DIR = Path(__file__).resolve().parents[1]
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load module from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


try:
    research_schema = load_module("research_schema", APP_DIR / "backend" / "schemas" / "research.py")
    ResearchRequest = research_schema.ResearchRequest
except ModuleNotFoundError as exc:
    ResearchRequest = None
    SCHEMA_IMPORT_ERROR = exc
else:
    SCHEMA_IMPORT_ERROR = None

try:
    from mult_agents.nodes import _dedupe_sources, _validate_and_fix_citations
except ModuleNotFoundError as exc:
    _dedupe_sources = None
    _validate_and_fix_citations = None
    NODES_IMPORT_ERROR = exc
else:
    NODES_IMPORT_ERROR = None


class ResearchContractTest(unittest.TestCase):
    @unittest.skipIf(ResearchRequest is None, f"Project dependency missing: {SCHEMA_IMPORT_ERROR}")
    def test_research_request_defaults(self):
        request = ResearchRequest(query="调研企业知识库 Agent 平台")

        self.assertEqual(request.user_id, "default_user")
        self.assertEqual(request.thread_id, "default_thread")
        self.assertEqual(request.tenant_id, "default_tenant")
        self.assertIsNone(request.max_iterations)
        self.assertIsNone(request.enable_memory)

    @unittest.skipIf(_validate_and_fix_citations is None, f"Project dependency missing: {NODES_IMPORT_ERROR}")
    def test_validate_and_fix_citations_removes_unknown_ids(self):
        content = "结论 A 来自 [WEB1_1-1]，结论 B 来自 [WEB9_9-9]。"
        fixed, used_ids = _validate_and_fix_citations(content, {"WEB1_1-1"})

        self.assertIn("[WEB1_1-1]", fixed)
        self.assertNotIn("[WEB9_9-9]", fixed)
        self.assertEqual(used_ids, ["WEB1_1-1"])

    @unittest.skipIf(_dedupe_sources is None, f"Project dependency missing: {NODES_IMPORT_ERROR}")
    def test_dedupe_sources_keeps_first_record(self):
        records = [
            {"url": "https://example.com/a", "title": "A", "snippet": "first"},
            {"url": "https://example.com/a", "title": "A", "snippet": "duplicate"},
            {"url": "https://example.com/b", "title": "B", "snippet": "second"},
        ]

        deduped = _dedupe_sources(records, ["url", "title"])

        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["snippet"], "first")
        self.assertEqual(deduped[1]["url"], "https://example.com/b")


if __name__ == "__main__":
    unittest.main()
