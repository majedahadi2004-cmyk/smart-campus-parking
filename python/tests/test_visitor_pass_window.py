"""A visitor pass opens the gate only inside its time window (charter objective O3).

The real Database.lookups runs against a stand-in for Supabase's REST API that
applies the lte/gte filters of the request, as PostgREST does.
"""

import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest

from app.db import Database
from app.rules import decide

NOW = datetime.now(timezone.utc)


def decision_for(valid_from, valid_until):
    row = {"id": "vp1", "plate_number": "TST-9001", "valid_from": valid_from.isoformat(), "valid_until": valid_until.isoformat()}

    def rest(request):
        if not request.url.path.endswith("/visitor_passes"):
            return httpx.Response(200, json=[])
        query = request.url.params
        found = query["plate_number"] == "eq.TST-9001"
        for field in ("valid_from", "valid_until"):
            if field in query:  # a missing filter would let a pass outside its window through
                operator, value = query[field].split(".", 1)
                limit, actual = datetime.fromisoformat(value), datetime.fromisoformat(row[field])
                found = found and (actual <= limit if operator == "lte" else actual >= limit)
        return httpx.Response(200, json=[row] if found else [])

    async def run():
        async with httpx.AsyncClient(transport=httpx.MockTransport(rest)) as client:
            settings = SimpleNamespace(supabase_url="http://test", supabase_service_key="test")
            return await Database(settings, client).lookups("TST-9001", known_plates=[])

    return decide("TST-9001", 0.95, asyncio.run(run()), today=date.today()).decision


@pytest.mark.parametrize("start,end,expected", [
    (-1, 1, "allow"),   # inside the window
    (-3, -1, "deny"),   # expired an hour ago
    (1, 3, "deny"),     # starts in an hour
])
def test_pass_counts_only_inside_its_window(start, end, expected):
    assert decision_for(NOW + timedelta(hours=start), NOW + timedelta(hours=end)) == expected
