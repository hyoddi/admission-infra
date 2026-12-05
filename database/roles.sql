-- Run as postgres against database postgres on a fresh project installation.
-- Passwords are deliberately excluded; set project_app using psql \password.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'project_owner') THEN
        CREATE ROLE project_owner NOLOGIN;
    END IF;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'project_app') THEN
        CREATE ROLE project_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION;
    END IF;
END
$$;
