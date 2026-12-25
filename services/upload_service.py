import hashlib
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv()

API_KEY = (os.getenv("GEMINI_API_KEY") or os.getenv("API_KEY") or "").strip()
STORE_DISPLAY_NAME = os.getenv("STORE_DISPLAY_NAME", "optisigns-store").strip()
ARTICLES_DIR = Path(os.getenv("ARTICLES_DIR", "articles"))
MAX_TOKENS_PER_CHUNK = int(os.getenv("MAX_TOKENS_PER_CHUNK", "500"))
MAX_OVERLAP_TOKENS = int(os.getenv("MAX_OVERLAP_TOKENS", "50"))

if not API_KEY:
    raise ValueError("Missing GEMINI_API_KEY")

# Init Gemini Client
client = genai.Client(api_key=API_KEY)


def get_or_create_store(display_name: str = STORE_DISPLAY_NAME) -> str:
    """Find an existing store by display name, or create a new one."""
    for store in client.file_search_stores.list():
        if getattr(store, "display_name", "") == display_name:
            return store.name

    store = client.file_search_stores.create(config={"display_name": display_name})
    print(f"Created new store: {store.name}")
    return store.name


def delete_store(display_name: str = STORE_DISPLAY_NAME) -> None:
    """Force-delete every store matching display_name."""
    deleted = 0
    for store in client.file_search_stores.list():
        if getattr(store, "display_name", "") == display_name:
            client.file_search_stores.delete(name=store.name, config={"force": True})
            print(f"Deleted store: {store.name}")
            deleted += 1
    if deleted == 0:
        print(f"No store found with display_name='{display_name}'")


def list_all_stores() -> None:
    stores = list(client.file_search_stores.list())
    if not stores:
        print("No File Search stores found.")
        return
    for store in stores:
        print(f"- {store.name}  (display_name={getattr(store, 'display_name', '')})")


def get_metadata(document, key: str) -> str:
    for item in getattr(document, "custom_metadata", None) or []:
        if getattr(item, "key", "") == key:
            return getattr(item, "string_value", "") or ""
    return ""


def get_existing_docs(store_name: str) -> dict[str, list]:
    """Map source_path (or display_name) to list of Gemini document objects."""
    docs: dict[str, list] = {}
    for doc in client.file_search_stores.documents.list(parent=store_name):
        key = get_metadata(doc, "source_path") or getattr(doc, "display_name", "")
        docs.setdefault(key, []).append(doc)
    return docs


def delete_docs(docs: list) -> None:
    """Force-delete documents (force=True is required when chunks exist)."""
    for doc in docs:
        name = getattr(doc, "name", "")
        if name:
            client.file_search_stores.documents.delete(name=name, config={"force": True})


def wait_for_upload(operation) -> None:
    while not operation.done:
        time.sleep(2)
        operation = client.operations.get(operation)
    if operation.error:
        raise RuntimeError(str(operation.error))


def estimate_chunks(path: Path) -> int:
    words = len(path.read_text(encoding="utf-8", errors="replace").split())
    if words == 0:
        return 0
    step = max(1, MAX_TOKENS_PER_CHUNK - MAX_OVERLAP_TOKENS)
    return max(1, (words - MAX_OVERLAP_TOKENS + step - 1) // step)


def sync_articles() -> None:
    local_timezone = timezone(timedelta(hours=7))
    started_at = datetime.now(local_timezone).strftime("%Y-%m-%d %H:%M:%S %Z%z")
    print(f"[Sync started] {started_at}")

    if not ARTICLES_DIR.exists():
        print(f"Articles folder not found: {ARTICLES_DIR}")
        return

    md_files = sorted(ARTICLES_DIR.rglob("*.md"))
    if not md_files:
        print(f"No .md files found in {ARTICLES_DIR}")
        return

    store_name = get_or_create_store()
    print(f"Using store: {store_name}")

    existing_docs = get_existing_docs(store_name)
    added = updated = skipped = failed = 0
    total_chunks = 0

    for path in md_files:
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        rel_path = path.relative_to(ARTICLES_DIR).as_posix()
        old_docs = existing_docs.get(rel_path, [])

        # Skip if an identical hash is already uploaded
        same_docs = [d for d in old_docs if get_metadata(d, "source_hash") == sha]
        if same_docs:
            # Clean up any leftover duplicates with old hashes
            delete_docs([d for d in old_docs if d is not same_docs[0]])
            skipped += 1
            continue

        try:
            # 1. Upload the new version first (safer: old doc stays if upload fails)
            op = client.file_search_stores.upload_to_file_search_store(
                file=str(path),
                file_search_store_name=store_name,
                config={
                    "display_name": path.name,
                    "custom_metadata": [
                        {"key": "source_hash", "string_value": sha},
                        {"key": "source_path", "string_value": rel_path},
                    ],
                    "chunking_config": {
                        "white_space_config": {
                            "max_tokens_per_chunk": MAX_TOKENS_PER_CHUNK,
                            "max_overlap_tokens": MAX_OVERLAP_TOKENS,
                        }
                    },
                },
            )
            wait_for_upload(op)

            # 2. Only delete old version(s) after the new upload succeeds
            delete_docs(old_docs)

            if old_docs:
                updated += 1
                print(f"[UPDATED] {rel_path}")
            else:
                added += 1
                print(f"[ADDED]   {rel_path}")

            total_chunks += estimate_chunks(path)
        except Exception as exc:
            failed += 1
            print(f"[FAILED]  {rel_path} -> {exc}")

    print("\n--- Sync Summary ---")
    print(f"Completed at: {datetime.now(local_timezone).strftime('%Y-%m-%d %H:%M:%S %Z%z')}")
    print(f"Files: {len(md_files)} | added: {added} | updated: {updated} | skipped: {skipped} | failed: {failed}")
    print(f"Estimated chunks embedded this run: {total_chunks}")


if __name__ == "__main__":
    if "--list" in sys.argv:
        list_all_stores()
    elif "--delete" in sys.argv:
        delete_store()
    elif "--reset" in sys.argv:
        delete_store()
        sync_articles()
    else:
        sync_articles()