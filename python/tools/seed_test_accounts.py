r"""Creates (or resets) three synthetic test accounts for demos and API tests.

    .venv\Scripts\python tools\seed_test_accounts.py

  test.admin@example.com     role admin
  test.security@example.com  role security
  test.staff@example.com     role staff

The emails are made up (example.com is reserved for examples) and no email is
sent. Each run makes new random passwords and writes them to python/.env as
TEST_<ROLE>_EMAIL / TEST_<ROLE>_PASSWORD. Nothing is printed except the emails,
so passwords never end up in a terminal log or in Git (.env is ignored).
Uses the secret key, so it only runs on the laptop.
"""

from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.settings import ENV_FILE, get_settings  # noqa: E402

ACCOUNTS = [("admin", "Test Admin"), ("security", "Test Officer"), ("staff", "Test Staff")]


def main() -> None:
    settings = get_settings()
    base = settings.supabase_url.rstrip("/")
    key = settings.supabase_service_key
    headers = {"apikey": key}
    if key.startswith("eyJ"):
        headers["Authorization"] = f"Bearer {key}"

    with httpx.Client(timeout=20, headers=headers) as client:
        existing = client.get(f"{base}/auth/v1/admin/users", params={"per_page": 1000})
        existing.raise_for_status()
        by_email = {u["email"]: u["id"] for u in existing.json().get("users", [])}

        env = ENV_FILE.read_text(encoding="utf-8")
        for role, name in ACCOUNTS:
            email = f"test.{role}@example.com"
            password = secrets.token_urlsafe(12)
            if email in by_email:
                user_id = by_email[email]
                r = client.put(f"{base}/auth/v1/admin/users/{user_id}", json={"password": password, "email_confirm": True})
            else:
                r = client.post(f"{base}/auth/v1/admin/users", json={"email": email, "password": password, "email_confirm": True})
            if r.status_code >= 400:
                sys.exit(f"{email}: auth error HTTP {r.status_code}")
            user_id = r.json()["id"]
            r = client.post(
                f"{base}/rest/v1/profiles",
                params={"on_conflict": "user_id"},
                headers={"Prefer": "resolution=merge-duplicates,return=minimal"},
                json={"user_id": user_id, "display_name": name, "role": role, "is_active": True},
            )
            if r.status_code >= 400:
                sys.exit(f"{email}: profile error HTTP {r.status_code} {r.text[:200]}")
            for field, value in ((f"TEST_{role.upper()}_EMAIL", email), (f"TEST_{role.upper()}_PASSWORD", password)):
                line = f"{field}={value}"
                env, n = re.subn(rf"^{field}=.*$", line, env, flags=re.M)
                if not n:
                    env = env.rstrip("\n") + "\n" + line + "\n"
            print(f"ready: {email} ({role})")
        ENV_FILE.write_text(env, encoding="utf-8")
    print("Passwords saved in python/.env (not shown).")


if __name__ == "__main__":
    main()
