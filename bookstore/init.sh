#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username postgres --dbname bookstore <<'SQL'
\getenv password APP_PASSWORD
CREATE ROLE catalog_app LOGIN PASSWORD :'password';
GRANT CREATE ON SCHEMA public TO catalog_app;
SQL
