import argparse
import logging
import sys
from pathlib import Path

from dotenv import load_dotenv

if __package__ is None or __package__ == "":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    __package__ = "mult_agents.rag"

from mult_agents.config import AppConfig
from mult_agents.rag.core import RAGConfig, RAGSystem


SUPPORTED_PATTERNS = ("*.txt", "*.md", "*.markdown")


def collect_paths(input_path: Path) -> list[Path]:
    if input_path.is_file():
        return [input_path]
    paths: list[Path] = []
    for pattern in SUPPORTED_PATTERNS:
        paths.extend(sorted(input_path.rglob(pattern)))
    return paths


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Ingest Markdown/TXT files into the local RAG collection.")
    parser.add_argument("--path", required=True, help="File or directory to ingest.")
    parser.add_argument("--collection", default=None, help="Override Milvus collection name.")
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    project_root = Path(__file__).resolve().parents[3]
    env_path = project_root / ".env"
    if env_path.exists():
        load_dotenv(env_path)

    args = parse_args()
    config = AppConfig.from_file(project_root / "config.json")
    rag_config = RAGConfig(
        milvus_host=config.milvus_host,
        milvus_port=config.milvus_port,
        collection_name=args.collection or config.milvus_collection,
    )
    rag = RAGSystem(api_key=config.api_key, config=rag_config)

    input_path = Path(args.path).expanduser().resolve()
    if not input_path.exists():
        raise FileNotFoundError(str(input_path))

    paths = collect_paths(input_path)
    if not paths:
        raise ValueError(f"No supported files found under {input_path}")

    total_chunks = rag.ingest_paths(paths)
    print(f"Ingest completed | files={len(paths)} | chunks={total_chunks} | collection={rag_config.collection_name}")


if __name__ == "__main__":
    main()
