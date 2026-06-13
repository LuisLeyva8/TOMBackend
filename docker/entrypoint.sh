#!/bin/sh
set -e

echo "==> Applying migrations..."
python scripts/migrate.py

echo "==> Seeding database..."
python scripts/seed.py --demo

echo "==> Starting server..."
exec uvicorn app.main:app --host 0.0.0.0 --port 8000
