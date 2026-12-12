"""Describe the Google Cloud credentials the tool is going to use."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

TOKENINFO_URL = "https://oauth2.googleapis.com/tokeninfo"


def credentials_source() -> str:
    """Where Application Default Credentials come from on this machine."""
    env = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if env:
        return f"{env} (GOOGLE_APPLICATION_CREDENTIALS)"
    config_dir = os.environ.get("CLOUDSDK_CONFIG")
    if not config_dir:
        if os.name == "nt":
            config_dir = os.path.join(os.environ.get("APPDATA", ""), "gcloud")
        else:
            config_dir = os.path.join(os.path.expanduser("~"), ".config", "gcloud")
    path = Path(config_dir) / "application_default_credentials.json"
    if path.exists():
        return str(path)
    return "runtime environment (for example a service account attached to the machine)"


def _user_email(credentials: Any) -> str | None:
    """Ask Google which account an access token belongs to."""
    import requests
    from google.auth.transport.requests import Request

    credentials.refresh(Request())
    response = requests.post(TOKENINFO_URL, data={"access_token": credentials.token}, timeout=10)
    return response.json().get("email") if response.ok else None


def describe_credentials() -> dict[str, str | None]:
    """Return the account, its kind, where the credentials come from and the project.

    Raises ``google.auth.exceptions.DefaultCredentialsError`` when no
    credentials are configured. The account is ``None`` when it cannot be
    determined (for example without network access).
    """
    import google.auth

    credentials, project = google.auth.default()
    account = getattr(credentials, "service_account_email", None)
    if account:
        kind = "service account"
        if account == "default":  # attached service account, name known after a refresh
            try:
                from google.auth.transport.requests import Request

                credentials.refresh(Request())
                account = credentials.service_account_email
            except Exception:
                account = None
    else:
        kind = "user"
        try:
            account = _user_email(credentials)
        except Exception:
            account = None
    return {
        "account": account,
        "kind": kind,
        "source": credentials_source(),
        "project": getattr(credentials, "quota_project_id", None) or project,
    }
