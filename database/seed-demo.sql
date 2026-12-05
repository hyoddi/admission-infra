-- The caller supplies test_hash generated from the PUBLIC demonstration password.
BEGIN;
SET LOCAL ROLE project_owner;
INSERT INTO public.announcement(id, title, release_at)
VALUES (1, '모의 대학 합격자 발표', CURRENT_TIMESTAMP - INTERVAL '1 minute')
ON CONFLICT (id) DO NOTHING;
INSERT INTO public.applicants
    (application_no,password_hash,applicant_name,department,result,waitlist_no)
VALUES
    ('20260001', :'test_hash', '가상학생1', '컴퓨터공학과', 'accepted', NULL),
    ('20260002', :'test_hash', '가상학생2', '영어과', 'rejected', NULL),
    ('20260003', :'test_hash', '가상학생3', '전자공학과', 'waitlisted', 7)
ON CONFLICT (application_no) DO NOTHING;
COMMIT;
