r"""Backs up the data of every project table to python/backups/<date-time>/.

    .venv\Scripts\python tools\backup_data.py            back up now
    .venv\Scripts\python tools\backup_data.py --check    back up, then compare row counts

Uses the server key from python/.env (it never leaves this laptop) and reads
each table page by page, so row-level security does not hide rows. The tables'
structure and access rules are not here: they are in database/schema.sql and
database/security.sql in the repository. Login accounts (auth.users) and the
temporary photos are not included (see the Task 8 recovery plan).
The backups folder is in .gitignore: it holds real data, never commit it.
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.settings import get_settings  # noqa: E402

TABLES = ["parking_lots", "profiles", "vehicles", "vehicle_permits", "visitor_passes",
          "sensor_events", "gate_events", "security_reviews", "permit_type_lots", "violations"]
ORDER = {"profiles": "user_id", "permit_type_lots": "permit_type,lot_id"}  # every other table has an id
PAGE = 1000


def main() -> None:
    s = get_settings()
    base = s.supabase_url.rstrip("/") + "/rest/v1/"
    key = s.supabase_service_key
    headers = {"apikey": key, "Authorization": f"Bearer {key}", "Prefer": "count=exact"}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%SZ")
    out = Path(__file__).resolve().parent.parent / "backups" / stamp
    out.mkdir(parents=True)
    manifest = {"taken_at": stamp, "tables": {}}
    with httpx.Client(timeout=60) as client:
        for table in TABLES:
            rows, start = [], 0
            while True:
                r = client.get(base + table, headers={**headers, "Range": f"{start}-{start + PAGE - 1}"},
                               params={"select": "*", "order": ORDER.get(table, "id")})
                r.raise_for_status()
                rows += r.json()
                total = int(r.headers.get("content-range", "*/0").split("/")[-1] or 0)
                start += PAGE
                if start >= total:
                    break
            data = json.dumps(rows, indent=1, ensure_ascii=False).encode("utf-8")
            (out / f"{table}.json").write_bytes(data)
            manifest["tables"][table] = {"rows": len(rows), "server_count": total, "sha256": hashlib.sha256(data).hexdigest()}
            print(f"{table:<18} {len(rows):>6} rows")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    ok = all(t["rows"] == t["server_count"] for t in manifest["tables"].values())
    print(f"\nSaved to {out.name}/ · every table complete: {ok}")
    if "--check" in sys.argv:
        for table, info in manifest["tables"].items():
            back = json.loads((out / f"{table}.json").read_text(encoding="utf-8"))
            assert len(back) == info["rows"], table
        print("Check: every file reads back with the same row count.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
