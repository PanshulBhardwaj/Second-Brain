from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config import VAULT

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
DAYS_BACK = 1
DAYS_AHEAD = 14


def get_service():
    creds = None
    if Path("token.json").exists():
        creds = Credentials.from_authorized_user_file("token.json", SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file("credentials.json", SCOPES)
            creds = flow.run_local_server(port=0)
        Path("token.json").write_text(creds.to_json(), encoding="utf-8")
    return build("calendar", "v3", credentials=creds)


def main():
    service = get_service()
    now = datetime.now().astimezone()
    start = (now - timedelta(days=DAYS_BACK)).replace(hour=0, minute=0, second=0, microsecond=0)
    end = now + timedelta(days=DAYS_AHEAD)

    events = service.events().list(
        calendarId="primary",
        timeMin=start.isoformat(),
        timeMax=end.isoformat(),
        singleEvents=True,
        orderBy="startTime",
        maxResults=250,
    ).execute().get("items", [])

    by_day = defaultdict(list)
    for e in events:
        s = e["start"].get("dateTime")
        if s:
            dt = datetime.fromisoformat(s)
            day, when = dt.date().isoformat(), dt.strftime("%H:%M")
        else:
            day, when = e["start"]["date"], "All day"
        line = f"- {when} {e.get('summary', '(no title)')}"
        if e.get("location"):
            line += f" @ {e['location']}"
        by_day[day].append(line)

    out_dir = VAULT / "inbox" / "calendar"
    out_dir.mkdir(parents=True, exist_ok=True)
    for day, lines in by_day.items():
        text = f"---\ndate: {day}\nsource: calendar\n---\n\n# {day}\n\n" + "\n".join(lines) + "\n"
        (out_dir / f"{day}.md").write_text(text, encoding="utf-8")
    print(f"Wrote {len(by_day)} day notes from {len(events)} events to {out_dir}")


if __name__ == "__main__":
    main()