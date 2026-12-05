#!/bin/sh
set -eu
alembic upgrade head
exec uvicorn citerag.api:create_app --factory --host 0.0.0.0 --port 8000
