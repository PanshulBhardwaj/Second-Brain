import re
from collections import defaultdict
from pathlib import Path

from config import VAULT, DAY_FIRST

RAW = VAULT / "inbox" / "whatsapp" / "raw"
OUT = VAULT / "inbox" / "whatsapp"
# Handles both common export formats:
# 12/02/2026, 14:05 - Name: text      and      [12/02/2026, 2:05:11 PM] Name: text
LINE = re.compile(
    r"^\[?(\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}),?\s+"
    r"(\d{1,2}:\d{2}(?::\d{2})?(?:\s?[APap][Mm])?)\]?\s*[-–]?\s*"
    r"([^:]+?):\s(.*)$"
)


def parse(path):
    msgs = []
    for raw in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.replace("\u200e", "").replace("\u202f", " ").strip()
        m = LINE.match(line)
        if m:
            msgs.append([m.group(1), m.group(2), m.group(3), m.group(4)])
        elif msgs and line:
            msgs[-1][3] += "\n" + line  # continuation of a multi-line message
    return msgs

def iso(d):
    a, b, y = re.split(r"[/.\-]", d)
    if len(y) == 2:
        y = "20" + y
    day, mon = (a, b) if DAY_FIRST else (b, a)
    return f"{y}-{int(mon):02d}-{int(day):02d}"


def main():
    if not RAW.exists():
        print(f"Create this folder and add exports: {RAW}")
        return
    for f in RAW.glob("*.txt"):
        contact = re.sub(r"^WhatsApp Chat (with|-)\s*", "", f.stem).strip()
        msgs = parse(f)
        if not msgs:
            print(f"No messages parsed in {f.name} (format not recognised)")
            continue
        by_day = defaultdict(list)
        for d, t, who, text in msgs:
            by_day[d].append(f"- {t} **{who}:** {text}")
        for d, lines in by_day.items():
            day = iso(d)
            name = f"{contact} {day}.md"
            body = (
                f'---\nsource: whatsapp\nchat: "{contact}"\ndate: {day}\n---\n\n'
                f"# {contact} — {d}\n\n" + "\n".join(lines) + "\n"
            )
            (OUT / name).write_text(body, encoding="utf-8")
        print(f"{contact}: {len(msgs)} messages in {len(by_day)} day notes")


if __name__ == "__main__":
    main()