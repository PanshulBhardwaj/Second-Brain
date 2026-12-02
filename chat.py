from datetime import date

import chromadb
import ollama

from config import VAULT, ME_NAME

col = chromadb.PersistentClient(path="chroma_db").get_or_create_collection("vault")
MODEL = "llama3.2"

SYSTEM = (
    "You are my personal second-brain assistant. Answer using ONLY the notes provided "
    "(emails, calendar, notes). If the notes don't contain the answer, say what you did find. "
    "Mention the note name when it helps. Be concise."
)


def todays_calendar():
    p = VAULT / "inbox" / "calendar" / f"{date.today().isoformat()}.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def latest_chat(question, max_lines=40):
    words = set(question.lower().replace("?", "").split())
    folder = VAULT / "inbox" / "whatsapp"
    by_contact = {}
    for f in folder.glob("*.md"):
        contact, _, day = f.stem.rpartition(" ")
        by_contact.setdefault(contact, []).append((day, f))
    out = []
    for contact, files in by_contact.items():
        if words & {w for w in contact.lower().split() if len(w) > 2}:
            day, f = max(files)
            lines = f.read_text(encoding="utf-8").splitlines()[-max_lines:]
            out.append(f"Latest WhatsApp with {contact} ({day}):\n" + "\n".join(lines))
    return "\n\n".join(out)


def ask(question, history):
    recent = latest_chat(question)
    hits = col.query(query_texts=[question], n_results=6)
    context = "\n\n---\n\n".join(
        f"[{m['path']}]\n{d}" for d, m in zip(hits["documents"][0], hits["metadatas"][0])
    )
    prompt = (
        f"Today's date: {date.today().isoformat()}\n"
        f"The user is '{ME_NAME}'. Messages by {ME_NAME} are the user's own.\n\n"
        f"Today's calendar note:\n{todays_calendar() or '(none)'}\n\n"
        f"Most recent chat lines (chronological, last line = newest):\n{recent or '(none)'}\n\n"
        f"Relevant notes:\n{context}\n\nQuestion: {question}"
    )
    messages = [{"role": "system", "content": SYSTEM}] + history + [
        {"role": "user", "content": prompt}
    ]
    reply = ollama.chat(model=MODEL, messages=messages)["message"]["content"]
    history.append({"role": "user", "content": question})
    history.append({"role": "assistant", "content": reply})
    return reply


if __name__ == "__main__":
    history = []
    print("Second brain ready. Type 'exit' to quit.")
    while True:
        q = input("\nYou: ").strip()
        if q.lower() in ("exit", "quit"):
            break
        if q:
            print("\nBrain:", ask(q, history))