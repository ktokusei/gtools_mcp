#!/usr/bin/env python3
"""
Quick verification that saved credentials are valid and can auto-refresh.
Run after auth_setup.py.

  uv run python verify_auth.py
"""
import json
import sys
from pathlib import Path
from datetime import datetime, timezone

CRED_FILE = Path.home() / ".google_workspace_mcp" / "credentials" / "ken.tokusei%40gmail.com.json"


def main():
    if not CRED_FILE.exists():
        print(f"ERROR: No credentials at {CRED_FILE}")
        print("Run auth_setup.py first.")
        sys.exit(1)

    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        import googleapiclient.discovery
    except ImportError:
        print("ERROR: google-auth not found. Run: uv run python verify_auth.py")
        sys.exit(1)

    data = json.loads(CRED_FILE.read_text())
    creds = Credentials(
        token=data["token"],
        refresh_token=data["refresh_token"],
        token_uri=data["token_uri"],
        client_id=data["client_id"],
        client_secret=data["client_secret"],
        scopes=data["scopes"],
    )

    print(f"Token valid: {creds.valid}")
    print(f"Expiry:      {data.get('expiry', 'n/a')}")
    print(f"Has refresh: {bool(creds.refresh_token)}")
    print(f"Scopes:      {sorted(creds.scopes)}")

    if not creds.valid:
        print("\nRefreshing...")
        creds.refresh(Request())
        print(f"Refreshed OK. New expiry: {creds.expiry}")
        # Write back updated token
        updated = json.loads(CRED_FILE.read_text())
        updated["token"] = creds.token
        if creds.expiry:
            expiry_dt = creds.expiry.replace(tzinfo=timezone.utc) if creds.expiry.tzinfo is None else creds.expiry
            updated["expiry"] = expiry_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        CRED_FILE.write_text(json.dumps(updated, indent=2))

    # Quick smoke test: hit Gmail
    print("\nSmoke tests:")
    try:
        svc = googleapiclient.discovery.build("gmail", "v1", credentials=creds)
        profile = svc.users().getProfile(userId="me").execute()
        print(f"  Gmail: OK (email={profile.get('emailAddress')})")
    except Exception as e:
        print(f"  Gmail: FAILED — {e}")

    try:
        svc = googleapiclient.discovery.build("calendar", "v3", credentials=creds)
        result = svc.calendarList().list(maxResults=1).execute()
        print(f"  Calendar: OK ({len(result.get('items', []))} calendar(s))")
    except Exception as e:
        print(f"  Calendar: FAILED — {e}")

    try:
        svc = googleapiclient.discovery.build("drive", "v3", credentials=creds)
        result = svc.files().list(pageSize=1, fields="files(id,name)").execute()
        print(f"  Drive: OK ({len(result.get('files', []))} file(s) returned)")
    except Exception as e:
        print(f"  Drive: FAILED — {e}")

    try:
        svc = googleapiclient.discovery.build("tasks", "v1", credentials=creds)
        result = svc.tasklists().list(maxResults=1).execute()
        print(f"  Tasks: OK ({len(result.get('items', []))} tasklist(s))")
    except Exception as e:
        print(f"  Tasks: FAILED — {e}")

    print("\nAll done.")


if __name__ == "__main__":
    main()
