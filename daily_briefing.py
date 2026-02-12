#!/usr/bin/env python3
"""
EA Daily Briefing — Morning email combining Linear, Google Calendar, and Gmail.
Runs via GitHub Actions cron or locally.
"""

import os
import json
import datetime
import requests
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

# ─── Config ───────────────────────────────────────────────────────────────────

LINEAR_API_KEY = os.environ["LINEAR_API_KEY"]
ANTHROPIC_API_KEY = os.environ["ANTHROPIC_API_KEY"]
RESEND_API_KEY = os.environ["RESEND_API_KEY"]
EMAIL_TO = os.environ["EMAIL_TO"]
EMAIL_FROM = os.environ.get("EMAIL_FROM", "EA Briefing <briefing@yourdomain.com>")

# Google OAuth2 — stored as JSON string in GitHub secret
GOOGLE_CREDENTIALS_JSON = os.environ.get("GOOGLE_CREDENTIALS_JSON", "{}")

TIMEZONE = "America/Vancouver"

# ─── Google Auth ──────────────────────────────────────────────────────────────

def get_google_credentials():
    """Build Google credentials from stored OAuth2 refresh token."""
    creds_data = json.loads(GOOGLE_CREDENTIALS_JSON)
    if not creds_data:
        return None

    creds = Credentials(
        token=creds_data.get("token"),
        refresh_token=creds_data.get("refresh_token"),
        token_uri=creds_data.get("token_uri", "https://oauth2.googleapis.com/token"),
        client_id=creds_data.get("client_id"),
        client_secret=creds_data.get("client_secret"),
        scopes=creds_data.get("scopes", [
            "https://www.googleapis.com/auth/calendar.readonly",
            "https://www.googleapis.com/auth/gmail.readonly",
        ]),
    )

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return creds


# ─── Data Fetchers ────────────────────────────────────────────────────────────

def fetch_linear_issues():
    """Fetch all active issues assigned to me from Linear."""
    query = """
    query {
        viewer {
            assignedIssues(
                filter: {
                    state: { type: { nin: ["completed", "canceled"] } }
                }
                orderBy: updatedAt
                first: 50
            ) {
                nodes {
                    identifier
                    title
                    priority
                    state { name type }
                    project { name }
                    dueDate
                    labels { nodes { name } }
                    updatedAt
                }
            }
        }
    }
    """
    resp = requests.post(
        "https://api.linear.app/graphql",
        json={"query": query},
        headers={"Authorization": LINEAR_API_KEY, "Content-Type": "application/json"},
    )
    resp.raise_for_status()
    data = resp.json()
    issues = data.get("data", {}).get("viewer", {}).get("assignedIssues", {}).get("nodes", [])

    formatted = []
    for issue in issues:
        priority_map = {0: "None", 1: "Urgent", 2: "High", 3: "Normal", 4: "Low"}
        priority_val = issue.get("priority", 0)
        labels = [l["name"] for l in issue.get("labels", {}).get("nodes", [])]
        formatted.append({
            "id": issue["identifier"],
            "title": issue["title"],
            "priority": priority_map.get(priority_val, "None"),
            "status": issue["state"]["name"],
            "project": issue.get("project", {}).get("name", "No project") if issue.get("project") else "No project",
            "due": issue.get("dueDate"),
            "labels": labels,
        })

    return formatted


def fetch_calendar_events():
    """Fetch today's Google Calendar events."""
    creds = get_google_credentials()
    if not creds:
        return [{"note": "Google Calendar not connected — add GOOGLE_CREDENTIALS_JSON secret"}]

    service = build("calendar", "v3", credentials=creds)

    now = datetime.datetime.now(datetime.timezone.utc)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    end_of_day = start_of_day + datetime.timedelta(days=1)

    events_result = service.events().list(
        calendarId="primary",
        timeMin=start_of_day.isoformat(),
        timeMax=end_of_day.isoformat(),
        maxResults=20,
        singleEvents=True,
        orderBy="startTime",
        timeZone=TIMEZONE,
    ).execute()

    events = events_result.get("items", [])
    formatted = []
    for event in events:
        start = event["start"].get("dateTime", event["start"].get("date", ""))
        end = event["end"].get("dateTime", event["end"].get("date", ""))
        attendees = [a.get("email", "") for a in event.get("attendees", [])]
        formatted.append({
            "title": event.get("summary", "No title"),
            "start": start,
            "end": end,
            "location": event.get("location", ""),
            "attendees": attendees[:5],
            "meet_link": event.get("hangoutLink", ""),
        })

    return formatted if formatted else [{"note": "No meetings today — deep work day 🎯"}]


def fetch_gmail_summary():
    """Fetch unread and recent important emails from Gmail."""
    creds = get_google_credentials()
    if not creds:
        return {"unread_count": 0, "threads": [], "note": "Gmail not connected — add GOOGLE_CREDENTIALS_JSON secret"}

    service = build("gmail", "v1", credentials=creds)

    profile = service.users().getProfile(userId="me").execute()

    results = service.users().messages().list(
        userId="me",
        q="is:unread -category:promotions -category:social -category:forums",
        maxResults=10,
    ).execute()

    messages = results.get("messages", [])
    threads = []

    for msg in messages[:10]:
        msg_data = service.users().messages().get(
            userId="me",
            id=msg["id"],
            format="metadata",
            metadataHeaders=["From", "Subject", "Date"],
        ).execute()

        headers = {h["name"]: h["value"] for h in msg_data.get("payload", {}).get("headers", [])}
        threads.append({
            "from": headers.get("From", "Unknown"),
            "subject": headers.get("Subject", "No subject"),
            "date": headers.get("Date", ""),
            "snippet": msg_data.get("snippet", "")[:150],
        })

    return {
        "unread_count": len(messages),
        "threads": threads,
    }


# ─── Claude Analysis ─────────────────────────────────────────────────────────

def generate_briefing(linear_issues, calendar_events, gmail_summary):
    """Send all data to Claude for analysis and priority recommendations."""

    today = datetime.datetime.now().strftime("%A, %B %d, %Y")

    prompt = f"""You are Justin's executive assistant. Today is {today}.

Below is Justin's current data across Linear (tasks), Google Calendar (meetings), and Gmail (inbox). Generate a concise, actionable morning briefing email.

## Structure the email as:

### 🗓️ Today's Schedule
Summarize meetings chronologically. Flag prep needed, conflicts, or back-to-back blocks.

### 🔥 Top 3 Priorities
Based on urgency, due dates, and project importance, pick the 3 most important things to focus on today. Consider: Career & Job Search is URGENT priority. Apartment Search is HIGH priority.

### 📧 Inbox Highlights
Flag emails that need a response today. Ignore noise.

### 📋 Active Issues by Project
Group remaining Linear issues by project. Note anything blocked or overdue.

### 💡 Recommendation
One sentence on what kind of day this should be (deep work? meetings? admin catch-up?)

---

## LINEAR ISSUES
{json.dumps(linear_issues, indent=2)}

## CALENDAR EVENTS
{json.dumps(calendar_events, indent=2)}

## GMAIL SUMMARY
{json.dumps(gmail_summary, indent=2)}

---

Keep it concise and scannable. Use short bullets. No fluff. Justin prefers direct, to-the-point communication. Format the email in clean HTML suitable for email rendering.
"""

    resp = requests.post(
        "https://api.anthropic.com/v1/messages",
        headers={
            "x-api-key": ANTHROPIC_API_KEY,
            "content-type": "application/json",
            "anthropic-version": "2023-06-01",
        },
        json={
            "model": "claude-sonnet-4-5-20250514",
            "max_tokens": 2000,
            "messages": [{"role": "user", "content": prompt}],
        },
    )
    resp.raise_for_status()
    data = resp.json()
    return data["content"][0]["text"]


# ─── Email Sender ─────────────────────────────────────────────────────────────

def send_email(subject, html_body):
    """Send the briefing email via Resend."""
    resp = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {RESEND_API_KEY}",
            "Content-Type": "application/json",
        },
        json={
            "from": EMAIL_FROM,
            "to": [EMAIL_TO],
            "subject": subject,
            "html": html_body,
        },
    )
    resp.raise_for_status()
    print(f"Email sent: {resp.json()}")


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    print("🔄 Fetching Linear issues...")
    linear_issues = fetch_linear_issues()
    print(f"   Found {len(linear_issues)} active issues")

    print("🔄 Fetching calendar events...")
    calendar_events = fetch_calendar_events()
    print(f"   Found {len(calendar_events)} events")

    print("🔄 Fetching Gmail summary...")
    gmail_summary = fetch_gmail_summary()
    print(f"   Found {gmail_summary.get('unread_count', 0)} unread emails")

    print("🤖 Generating briefing with Claude...")
    briefing_html = generate_briefing(linear_issues, calendar_events, gmail_summary)

    today = datetime.datetime.now().strftime("%A, %b %d")
    subject = f"☀️ Daily Briefing — {today}"

    print("📧 Sending email...")
    send_email(subject, briefing_html)
    print("✅ Done!")


if __name__ == "__main__":
    main()
