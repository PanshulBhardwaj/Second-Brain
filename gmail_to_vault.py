import base64
import re
from email.utils import parsedate_to_datetime
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config import VAULT

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
TOKEN = "token_gmail.json"
QUERY = "newer_than:7d in:inbox -category:promotions -category:social"
MAX_EMAILS = 50
MAX_BODY_CHARS = 4000


def get_service():
    creds = None
    if Path(TOKEN).exists():
        creds = Credentials.from_authorized_user_file(TOKEN, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        Path(TOKEN).write_text(creds.to_json(), encoding="utf-8")
    return build("gmail", "v1", credentials=creds)


def decode(data):
    return base64.urlsafe_b64decode(data + "=" * (-len(data) % 4)).decode("utf-8", errors="replace")


def find_part(payload, mime):
    if payload.get("mimeType") == mime and payload.get("body", {}).get("data"):
        return decode(payload["body"]["data"])
    for part in payload.get("parts", []) or []:
        found = find_part(part, mime)
        if found:
            return found
    return ""


def get_body(payload):
    text = find_part(payload, "text/plain")
    if not text:
        html = find_part(payload, "text/html")
        text = re.sub(r"<[^>]+>", " ", html)
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    return text[:MAX_BODY_CHARS]


def clean_filename(s):
    return re.sub(r'[\\/:*?"<>|\r\n]', "", s).strip()[:50] or "no subject"


def main():
    service = get_service()
    ids = service.users().messages().list(
        userId="me", q=QUERY, maxResults=MAX_EMAILS
    ).execute().get("messages", [])

    out_dir = VAULT / "inbox" / "gmail"
    out_dir.mkdir(parents=True, exist_ok=True)

    for m in ids:
        msg = service.users().messages().get(userId="me", id=m["id"], format="full").execute()
        headers = {h["name"].lower(): h["value"] for h in msg["payload"]["headers"]}
        subject = headers.get("subject", "(no subject)")
        sender = headers.get("from", "")
        try:
            dt = parsedate_to_datetime(headers["date"])
            date_str, time_str = dt.date().isoformat(), dt.strftime("%H:%M")
        except Exception:
            date_str, time_str = "unknown", ""
        body = get_body(msg["payload"])

        safe_subject = subject.replace('"', "'")
        safe_sender = sender.replace('"', "'")
        text = (
            f'---\ndate: {date_str}\nsource: gmail\nfrom: "{safe_sender}"\n'
            f'subject: "{safe_subject}"\nthread: {msg["threadId"]}\n---\n\n'
            f"# {subject}\n\n**From:** {sender}  \n**Date:** {date_str} {time_str}\n\n{body}\n"
        )
        name = f"{date_str} {clean_filename(subject)} {m['id'][:6]}.md"
        (out_dir / name).write_text(text, encoding="utf-8")

    print(f"Wrote {len(ids)} emails to {out_dir}")


if __name__ == "__main__":
    main()