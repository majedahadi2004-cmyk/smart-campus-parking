"""Test settings: tests use fake users, so they must not write to the real
request log (python/logs/api.log). The console log is enough here."""

import os

os.environ["LOG_FILE"] = ""
