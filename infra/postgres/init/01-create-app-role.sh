#!/bin/sh
# Creates the restricted role the application connects as, and its database.
#
# Why: PostgreSQL superusers ignore row-level security, which would silently switch off tenant
# isolation (decision D-046). The admin (superuser) account is only used to run this script.
#
# Runs automatically the first time the Docker PostgreSQL volume is created
# (/docker-entrypoint-initdb.d), and in CI against the service container.
# Needs: POSTGRES_USER (admin), DB_NAME, DB_USER, DB_PASSWORD. Connection via PGHOST etc.
set -eu

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
  -v app_user="$DB_USER" -v app_password="$DB_PASSWORD" -v app_db="$DB_NAME" <<'EOSQL'
CREATE ROLE :"app_user" LOGIN PASSWORD :'app_password'
  NOSUPERUSER NOBYPASSRLS NOCREATEROLE CREATEDB;
CREATE DATABASE :"app_db" OWNER :"app_user";
EOSQL
