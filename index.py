from email.mime import text

import chromadb
from config import VAULT

CHUNK = 1000
OVERLAP = 150

client = chromadb.PersistentClient(path="chroma_db")
col = client.get_or_create_collection("vault")


def chunks(text):
    step = CHUNK - OVERLAP
    return [text[i:i + CHUNK] for i in range(0, max(len(text), 1), step)]

def front(text):
    meta = {}
    if text.startswith("---"):
        for line in text.split("---", 2)[1].splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip().strip('"')
    return meta


def main():
    ids, docs, metas = [], [], []
    for path in VAULT.rglob("*.md"):
        if ".obsidian" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore").strip()
        if not text:
            continue
        rel = str(path.relative_to(VAULT))
        source = path.relative_to(VAULT).parts[1] if len(path.relative_to(VAULT).parts) > 2 else "notes"
        fm = front(text)
        label = f"[{source} | {fm.get('chat') or fm.get('from', '')} | {fm.get('date', '')}]\n"
        for i, c in enumerate(chunks(text)):
            ids.append(f"{rel}::{i}")
            docs.append(label + c)
            metas.append({"path": rel, "source": source})

    for i in range(0, len(ids), 100):
        col.upsert(ids=ids[i:i+100], documents=docs[i:i+100], metadatas=metas[i:i+100])
    print(f"Indexed {len(ids)} chunks from {len(set(m['path'] for m in metas))} notes")


if __name__ == "__main__":
    main()