#!/usr/bin/env python3
"""
One-time setup: Generate Google OAuth2 credentials for the daily briefing.

Run this locally to authorize, then copy the output JSON into your
GitHub repo secret as GOOGLE_CREDENTIALS_JSON.

Prerequisites:
1. Go to https://console.cloud.google.com
2. Create a project (or use existing)
3. Enable Google Calendar API and Gmail API
4. Create OAuth 2.0 credentials (Desktop App type)
5. Download the client_secret JSON file
6. Run: python setup_google_auth.py path/to/client_secret.json
"""

import sys
import json
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/gmail.readonly",
]


def main():
    if len(sys.argv) < 2:
        print("Usage: python setup_google_auth.py <path_to_client_secret.json>")
        sys.exit(1)

    client_secret_path = sys.argv[1]

    flow = InstalledAppFlow.from_client_secrets_file(client_secret_path, SCOPES)
    creds = flow.run_local_server(port=0)

    creds_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes),
    }

    output = json.dumps(creds_data)

    print("\n" + "=" * 60)
    print("✅ Authorization successful!")
    print("=" * 60)
    print("\nCopy the JSON below and add it as a GitHub secret named:")
    print("  GOOGLE_CREDENTIALS_JSON")
    print("\n" + "-" * 60)
    print(output)
    print("-" * 60)
    print(f"\nCharacter count: {len(output)}")


if __name__ == "__main__":
    main()
