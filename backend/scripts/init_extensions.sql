-- This file is mounted to /docker-entrypoint-initdb.d/ and runs once on
-- first PostgreSQL container startup.

-- pgvector: needed for embedding similarity search
CREATE EXTENSION IF NOT EXISTS vector;

-- pg_trgm: needed for fuzzy text matching (project name deduplication)
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- btree_gist: needed for range exclusion constraints (optional, future use)
CREATE EXTENSION IF NOT EXISTS btree_gist;
