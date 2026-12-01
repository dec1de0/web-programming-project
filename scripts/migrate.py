"""Explicit migration command for an environment's DATABASE_URL.

Use DATABASE_URL for normal setup or MIGRATION_DATABASE_URL for a direct Neon
connection. This script never prints connection strings or loads production
credentials from the repository.
"""

import sys
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from alembic import command
from alembic.config import Config
from app.database import database_url

config = Config(str(ROOT / "alembic.ini"))
config.attributes["database_url"] = (
    os.getenv("MIGRATION_DATABASE_URL") or database_url()
)
command.upgrade(config, "head")
command.check(config)
print("Database migrations applied and schema verified.")
