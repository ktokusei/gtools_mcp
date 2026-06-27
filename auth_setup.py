#!/usr/bin/env python3
"""
One-time OAuth setup for google_workspace_mcp.
Saves credentials in the format expected by taylorwilsdon/google_workspace_mcp.

Usage (run from the google_workspace_mcp dir):
  uv run python auth_setup.py

Works headlessly on NAS: user visits auth URL on Mac browser, pastes back
the redirect URL (even if it didn't load — the code is in the URL).
"""
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from datetime import datetime, timezone

SCOPES = [
    # Identity scopes — taylorwilsdon uses these to key the credential file
    "openid",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/userinfo.email",
    # API scopes — must match exactly what the server requests in --read-only mode
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/drive.readonly",     # NOT drive.metadata.readonly
    "https://www.googleapis.com/auth/tasks.readonly",
]

CLIENT_SECRET_PATH = "/volume1/docker/gtasks-mcp/gcp-oauth.keys.json"
CRED_DIR = Path.home() / ".google_workspace_mcp" / "credentials"
USER_EMAIL = "ken.tokusei@gmail.com"
CRED_FILE = CRED_DIR / (USER_EMAIL + ".json")  # literal @, not %40


def main():
    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
    except ImportError:
        print("ERROR: google-auth-oauthlib not found. Run from the uv env:")
        print("  uv run python auth_setup.py")
        sys.exit(1)

    with open(CLIENT_SECRET_PATH) as f:
        client_config = json.load(f)

    flow = InstalledAppFlow.from_client_config(client_config, SCOPES)

    # Use http://localhost (registered redirect_uri in gcp-oauth.keys.json).
    # Google will redirect to http://localhost?code=...&state=... on the user's
    # Mac browser — the page won't load, but the URL contains the code.
    flow.redirect_uri = "http://localhost"

    auth_url, state = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="false",
        prompt="consent",
    )

    print("\n" + "="*60)
    print("STEP 1: Visit this URL in your Mac browser:")
    print("="*60)
    print(auth_url)
    print()
    print("STEP 2: Authorize all requested Google scopes.")
    print()
    print("STEP 3: After authorizing, your browser will try to load")
    print("  http://localhost?code=...  (the page won't load — that's OK).")
    print("  Copy the FULL URL from your browser's address bar and paste it here.")
    print()

    redirect_response = input("Paste the full redirect URL: ").strip()

    # Extract the code from the pasted URL
    parsed = urlparse(redirect_response)
    qs = parse_qs(parsed.query)
    if "code" not in qs:
        # Maybe they pasted just the code
        if redirect_response.startswith("4/"):
            code = redirect_response
        else:
            print("ERROR: Could not find 'code' in the URL. Got:", redirect_response)
            sys.exit(1)
    else:
        code = qs["code"][0]

    # Exchange code for tokens
    flow.fetch_token(code=code)
    creds = flow.credentials

    if not creds.refresh_token:
        print("WARNING: No refresh_token returned. You may need to revoke and re-authorize.")

    # Save in taylorwilsdon credential_store format
    expiry_str = None
    if creds.expiry:
        # Ensure UTC, strip microseconds for cleanliness
        expiry_dt = creds.expiry.replace(tzinfo=timezone.utc) if creds.expiry.tzinfo is None else creds.expiry
        expiry_str = expiry_dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    cred_data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": sorted(creds.scopes) if creds.scopes else sorted(SCOPES),
        "expiry": expiry_str,
    }

    CRED_DIR.mkdir(parents=True, exist_ok=True)
    CRED_DIR.chmod(0o700)
    CRED_FILE.write_text(json.dumps(cred_data, indent=2))
    CRED_FILE.chmod(0o600)

    print()
    print("="*60)
    print(f"Credentials saved to: {CRED_FILE}")
    print("Granted scopes:", sorted(creds.scopes) if creds.scopes else "(unknown)")
    print()
    print("Next: verify with  uv run python verify_auth.py")
    print("="*60)


if __name__ == "__main__":
    main()
