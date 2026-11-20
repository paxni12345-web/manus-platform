-- ==============================================================================
-- Manus Platform — PostgreSQL 16 Initialization
-- ==============================================================================
-- Executed on fresh cluster initialization by POSTGRES_USER.
-- Configures required extensions and least-privilege non-superuser roles.
-- Do NOT hardcode passwords here; assign login credentials via env/vault.

CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Defense-in-depth: prevent arbitrary roles from creating objects in public.
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

-- Least-privilege runtime application role (no SUPERUSER, respects RLS).
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'manus_app') THEN
        CREATE ROLE manus_app WITH
            NOLOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOBYPASSRLS;
    END IF;
END
$$;

-- Least-privilege read-only role for reporting and audit inspection.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'manus_readonly') THEN
        CREATE ROLE manus_readonly WITH
            NOLOGIN
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOBYPASSRLS;
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO manus_app, manus_readonly;

-- Default privileges for tables and sequences created by the migration owner.
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO manus_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO manus_app;

ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT ON TABLES TO manus_readonly;
