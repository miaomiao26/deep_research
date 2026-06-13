import argparse
import time

from pymilvus import Collection, connections, utility


def main() -> None:
    parser = argparse.ArgumentParser(description="Delete Milvus rows by source metadata.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default="19530")
    parser.add_argument("--collection", default="mult_agent_memory")
    parser.add_argument("--source", required=True)
    args = parser.parse_args()

    connections.connect(alias="default", host=args.host, port=args.port)
    collection = Collection(args.collection)
    try:
        collection.release()
        time.sleep(1)
    except Exception as exc:
        print(f"release_skipped={exc}")

    collection.load()
    for _ in range(20):
        state = str(utility.load_state(args.collection))
        print(f"load_state={state}")
        if "Loaded" in state:
            break
        time.sleep(1)

    result = collection.delete(f'source == "{args.source}"')
    collection.flush()
    print(result)
    print(f"num_entities={collection.num_entities}")


if __name__ == "__main__":
    main()
