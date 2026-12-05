--
-- PostgreSQL database dump
--

\restrict VmadGqBl6f58TkEh4G26z3x5J2HVEA9qKKU8geIGC1adhVip85MwlbgDdqmBXkP

-- Dumped from database version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)
-- Dumped by pg_dump version 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1)

SET statement_timeout = 0;
SET lock_timeout = 0;
SET idle_in_transaction_session_timeout = 0;
SET client_encoding = 'UTF8';
SET standard_conforming_strings = on;
SELECT pg_catalog.set_config('search_path', '', false);
SET check_function_bodies = false;
SET xmloption = content;
SET client_min_messages = warning;
SET row_security = off;

SET default_tablespace = '';

SET default_table_access_method = heap;

--
-- Name: announcement; Type: TABLE; Schema: public; Owner: project_owner
--

CREATE TABLE public.announcement (
    id integer NOT NULL,
    title text NOT NULL,
    release_at timestamp with time zone NOT NULL,
    CONSTRAINT announcement_id_check CHECK ((id = 1))
);


ALTER TABLE public.announcement OWNER TO project_owner;

--
-- Name: applicants; Type: TABLE; Schema: public; Owner: project_owner
--

CREATE TABLE public.applicants (
    application_no text NOT NULL,
    password_hash text NOT NULL,
    applicant_name text NOT NULL,
    department text NOT NULL,
    result text NOT NULL,
    waitlist_no integer,
    CONSTRAINT applicants_result_check CHECK ((result = ANY (ARRAY['accepted'::text, 'rejected'::text, 'waitlisted'::text]))),
    CONSTRAINT applicants_waitlist_no_check CHECK ((waitlist_no > 0))
);


ALTER TABLE public.applicants OWNER TO project_owner;

--
-- Name: announcement announcement_pkey; Type: CONSTRAINT; Schema: public; Owner: project_owner
--

ALTER TABLE ONLY public.announcement
    ADD CONSTRAINT announcement_pkey PRIMARY KEY (id);


--
-- Name: applicants applicants_pkey; Type: CONSTRAINT; Schema: public; Owner: project_owner
--

ALTER TABLE ONLY public.applicants
    ADD CONSTRAINT applicants_pkey PRIMARY KEY (application_no);


--
-- Name: TABLE announcement; Type: ACL; Schema: public; Owner: project_owner
--

GRANT SELECT ON TABLE public.announcement TO project_app;


--
-- Name: TABLE applicants; Type: ACL; Schema: public; Owner: project_owner
--

GRANT SELECT ON TABLE public.applicants TO project_app;


--
-- PostgreSQL database dump complete
--

\unrestrict VmadGqBl6f58TkEh4G26z3x5J2HVEA9qKKU8geIGC1adhVip85MwlbgDdqmBXkP

