-- Run against project_db after schema.sql.
REVOKE ALL ON DATABASE project_db FROM PUBLIC;
GRANT CONNECT ON DATABASE project_db TO project_app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO project_app;
GRANT SELECT ON public.announcement, public.applicants TO project_app;
