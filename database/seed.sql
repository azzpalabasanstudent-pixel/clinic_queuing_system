-- =========================================================
-- SEED DATA (DML) - all names and numbers are FAKE
-- =========================================================
PRAGMA foreign_keys = ON;

INSERT INTO patients (full_name, birth_date, sex, contact_no, address, patient_type) VALUES
('Juan Dela Cruz',      '1990-05-14', 'Male',   '09171234501', 'Brgy. Dolores, San Fernando',   'Regular'),
('Maria Santos',        '1955-02-20', 'Female', '09171234502', 'Brgy. Sindalan, San Fernando',  'Senior'),
('Pedro Reyes',         '1988-11-02', 'Male',   '09171234503', 'Brgy. Telabastagan, SF',        'Regular'),
('Ana Lopez',           '1997-07-30', 'Female', '09171234504', 'Brgy. San Agustin, SF',         'Pregnant'),
('Jose Garcia',         '1949-09-09', 'Male',   '09171234505', 'Brgy. Del Pilar, SF',           'Senior'),
('Liza Mendoza',        '2001-01-25', 'Female', '09171234506', 'Brgy. Calulut, SF',             'Regular'),
('Carlos Bautista',     '1979-03-17', 'Male',   '09171234507', 'Brgy. Bulaon, SF',              'PWD'),
('Rosa Villanueva',     '1985-12-05', 'Female', '09171234508', 'Brgy. Magliman, SF',            'Regular'),
('Mark Aquino',         '2003-06-11', 'Male',   '09171234509', 'Brgy. Quebiawan, SF',           'Regular'),
('Grace Torres',        '1960-08-21', 'Female', '09171234510', 'Brgy. Juliana, SF',             'Senior'),
('Ramon Castillo',      '1993-04-04', 'Male',   '09171234511', 'Brgy. Lourdes, SF',             'Regular'),
('Elena Ramos',         '1999-10-19', 'Female', '09171234512', 'Brgy. Maimpis, SF',             'Regular'),
-- family members registered under Juan's online account (same contact number is allowed)
('Miguel Dela Cruz',    '2018-03-10', 'Male',   '09171234501', 'Brgy. Dolores, San Fernando',   'Regular'),
('Lourdes Dela Cruz',   '1952-07-15', 'Female', '09171234501', 'Brgy. Dolores, San Fernando',   'Senior');

-- Past visits (already Done / Cancelled). Every visit is a Consultation (Internal Medicine), fee 500.
INSERT INTO visits (patient_id, visit_date, ticket_no, priority_level, concern, fee, status, notes, time_in, time_served, time_done) VALUES
(1,  '2026-11-24', 'R-001', 'Regular', 'Fever and cough for 3 days',     500, 'Done', 'Viral URTI. Paracetamol, rest, fluids.',             '2026-11-24 08:05:00', '2026-11-24 08:20:00', '2026-11-24 08:35:00'),
(2,  '2026-11-24', 'P-001', 'Senior',  'Maintenance meds for high BP',   500, 'Done', 'BP controlled. Refilled amlodipine 5 mg.',          '2026-11-24 08:10:00', '2026-11-24 08:12:00', '2026-11-24 08:20:00'),
(3,  '2026-11-24', 'R-002', 'Regular', 'Medical certificate for work',   500, 'Done', 'Fit to work.',                                      '2026-11-24 08:30:00', '2026-11-24 08:40:00', '2026-11-24 08:45:00'),
(4,  '2026-11-25', 'P-001', 'Pregnant','Dizziness and nausea',           500, 'Done', 'Referred to OB-GYN for prenatal check.',            '2026-11-25 09:00:00', '2026-11-25 09:05:00', '2026-11-25 09:25:00'),
(5,  '2026-11-25', 'P-002', 'Senior',  'Blood sugar check',              500, 'Done', 'FBS 132. Continue metformin, diet advice.',         '2026-11-25 09:10:00', '2026-11-25 09:26:00', '2026-11-25 09:40:00'),
(6,  '2026-11-25', 'R-001', 'Regular', 'Headache',                       500, 'Cancelled', NULL,                                           '2026-11-25 09:15:00', NULL, NULL),
(7,  '2026-11-26', 'P-001', 'PWD',     'Chest discomfort when walking',  500, 'Done', 'ECG requested. Return with result.',                '2026-11-26 10:00:00', '2026-11-26 10:05:00', '2026-11-26 10:25:00'),
(8,  '2026-11-26', 'R-001', 'Regular', 'Follow-up on allergy',           500, 'Done', 'Improved. Continue cetirizine for 1 week.',         '2026-11-26 10:10:00', '2026-11-26 10:26:00', '2026-11-26 10:35:00'),
(1,  '2026-11-27', 'R-001', 'Regular', 'Follow-up on cough',             500, 'Done', 'Recovered. No further meds.',                       '2026-11-27 08:00:00', '2026-11-27 08:05:00', '2026-11-27 08:15:00'),
(9,  '2026-11-27', 'R-002', 'Regular', 'Stomach pain after meals',       500, 'Done', 'Gastritis. Omeprazole 20 mg before breakfast.',     '2026-11-27 08:20:00', '2026-11-27 08:25:00', '2026-11-27 08:40:00'),
(10, '2026-11-28', 'P-001', 'Senior',  'Joint pain on both knees',       500, 'Done', 'Osteoarthritis flare. Advised rest, paracetamol.',  '2026-11-28 09:00:00', '2026-11-28 09:02:00', '2026-11-28 09:20:00'),
(7,  '2026-11-29', 'P-001', 'PWD',     'Follow-up with ECG result',      500, 'Done', 'ECG normal. Continue lifestyle changes.',           '2026-11-29 09:30:00', '2026-11-29 09:31:00', '2026-11-29 09:45:00'),
(14, '2026-11-29', 'P-002', 'Senior',  'Cholesterol follow-up',          500, 'Done', 'LDL improved. Continue atorvastatin.',              '2026-11-29 09:40:00', '2026-11-29 09:46:00', '2026-11-29 10:00:00');

-- Today's waiting line (so the demo starts with a queue)
INSERT INTO visits (patient_id, visit_date, ticket_no, priority_level, concern, fee, status, time_in) VALUES
(11, date('now', 'localtime'), 'R-001', 'Regular', 'Stomach ache since last night', 500, 'Waiting', datetime('now', 'localtime', '-40 minutes')),
(2,  date('now', 'localtime'), 'P-001', 'Senior',  'BP check and refill',           500, 'Waiting', datetime('now', 'localtime', '-35 minutes')),
(12, date('now', 'localtime'), 'R-002', 'Regular', 'Medical certificate',           500, 'Waiting', datetime('now', 'localtime', '-30 minutes')),
(4,  date('now', 'localtime'), 'P-002', 'Pregnant','Dizziness',                     500, 'Waiting', datetime('now', 'localtime', '-20 minutes'));
