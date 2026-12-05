BEGIN;
SET LOCAL ROLE project_owner;

INSERT INTO applicants (
    application_no, password_hash, applicant_name,
    department, result, waitlist_no
)
SELECT
    (20261000 + n)::text,
    base.password_hash,
    '부하테스트학생' || n,
    '컴퓨터공학과',
    CASE n % 3
        WHEN 0 THEN 'accepted'
        WHEN 1 THEN 'rejected'
        ELSE 'waitlisted'
    END,
    CASE WHEN n % 3 = 2 THEN n ELSE NULL END
FROM generate_series(1, 1000) AS series(n)
CROSS JOIN (
    SELECT password_hash
    FROM applicants
    WHERE application_no = '20260001'
) AS base
ON CONFLICT (application_no) DO NOTHING;

COMMIT;

SELECT COUNT(*) AS total_applicants FROM applicants;

SELECT COUNT(*) AS load_test_applicants
FROM applicants
WHERE application_no BETWEEN '20261001' AND '20262000';
