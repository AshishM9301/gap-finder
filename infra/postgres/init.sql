-- Runs once, the first time the postgres volume is initialised.
-- Creates the pgvector extension. If the volume already exists, run this by hand:
--   docker compose exec postgres psql -U gapfinder -d gapfinder -c "CREATE EXTENSION IF NOT EXISTS vector;"

CREATE EXTENSION IF NOT EXISTS vector;
