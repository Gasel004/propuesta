import json
import os
import time
import urllib.parse
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone

import psycopg


@contextmanager
def db():
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        yield connection


def http_json(url: str, params: dict[str, str | float | int]) -> dict:
    request_url = f"{url}?{urllib.parse.urlencode(params)}"
    last_error: Exception | None = None
    for attempt in range(3):
        request = urllib.request.Request(request_url, headers={"User-Agent": "ClimaSense/0.1"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as error:
            last_error = error
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"request failed after retries: {last_error}")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def sleep_interval(variable: str) -> None:
    try:
        time.sleep(max(30, int(os.getenv(variable, "900"))))
    except KeyboardInterrupt:
        raise SystemExit(0)
