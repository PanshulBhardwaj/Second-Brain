import subprocess
import sys
from datetime import date
from pathlib import Path

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

import chat  # your existing chat.py (Ollama version)
from config import VAULT

HERE = Path(__file__).parent
app = FastAPI()
history = []

SCRIPTS = ["calendar_to_vault.py", "gmail_to_vault.py", "whatsapp_to_vault.py", "index.py"]


class Question(BaseModel):
    question: str


@app.get("/")
def home():
    return FileResponse(HERE / "static" / "index.html")


@app.get("/api/graph")
def graph():
    nodes = []
    for p in VAULT.rglob("*.md"):
        rel = p.relative_to(VAULT)
        if ".obsidian" in rel.parts:
            continue
        source = rel.parts[1] if rel.parts[0] == "inbox" and len(rel.parts) > 2 else "notes"
        nodes.append({"id": str(rel), "label": p.stem, "source": source})
    return {"nodes": nodes[:500], "total": len(nodes)}


@app.get("/api/today")
def today():
    text = chat.todays_calendar()
    if text.startswith("---"):
        text = text.split("---", 2)[-1]
    return {"date": date.today().isoformat(), "text": text.strip()}


@app.post("/api/chat")
def ask(q: Question):
    try:
        hits = chat.col.query(query_texts=[q.question], n_results=6)
        sources = list(dict.fromkeys(m["path"] for m in hits["metadatas"][0]))
        reply = chat.ask(q.question, history)
        return {"reply": reply, "sources": sources}
    except Exception as e:
        return {"reply": f"Something went wrong: {e}. Is Ollama running, and did you run index.py?", "sources": []}


@app.post("/api/clear")
def clear():
    history.clear()
    return {"ok": True}


@app.post("/api/sync")
def sync():
    results = []
    for s in SCRIPTS:
        if not (HERE / s).exists():
            continue
        r = subprocess.run([sys.executable, s], cwd=HERE, capture_output=True, text=True)
        results.append({"script": s, "ok": r.returncode == 0, "err": r.stderr[-300:]})
    return {"results": results}


if __name__ == "__main__":
    # 127.0.0.1 = only your own computer can open it
    uvicorn.run(app, host="127.0.0.1", port=8000)
