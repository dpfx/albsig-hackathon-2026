#!/bin/sh
# Runs once, when the database volume is created. Tests use this separate database.
# A shell script (not .sql) so it can use the credentials from .env.
set -e
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" \
    -c "CREATE DATABASE ${POSTGRES_DB}_test OWNER $POSTGRES_USER"
