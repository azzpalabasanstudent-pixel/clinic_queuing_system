-- =========================================================
-- Clinic Queuing and Management System - SCHEMA (DDL)
-- DBMS: SQLite 3
-- Clinic: 1 doctor (Internal Medicine) + 1 assistant
--
--   USERS    1 : M  PATIENTS   (one online account can register many patients,
--                               e.g. a parent registers self, child and mother)
--   PATIENTS 1 : M  VISITS     (every visit is one Consultation ticket)
-- =========================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS visits;
DROP TABLE IF EXISTS services;      -- removed: the clinic offers one service (Consultation)
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS users;

-- ---------------------------------------------------------
-- USERS: login accounts
--   admin   = clinic assistant / nurse
--   doctor  = the clinic doctor
--   patient = online account holder (patient, parent or guardian)
-- ---------------------------------------------------------
CREATE TABLE users (
    user_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    username       TEXT    NOT NULL UNIQUE,
    password_hash  TEXT    NOT NULL,                       -- never store plain passwords
    role           TEXT    NOT NULL CHECK (role IN ('admin', 'doctor', 'patient')),
    full_name      TEXT    NOT NULL,
    email          TEXT    UNIQUE,
    contact_no     TEXT    CHECK (contact_no IS NULL OR
                                  (length(contact_no) = 11 AND contact_no LIKE '09%')),
    photo          TEXT,                                   -- profile photo file name (uploads/avatars)
    is_active      INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- ---------------------------------------------------------
-- PATIENTS: the person who is actually consulted
--   account_id   = the online account that registered this patient
--                  (NULL = walk-in, registered by the front desk)
--   patient_type = Type of Patient; decides the queue lane
--                  Regular -> regular lane; PWD / Pregnant / Senior -> priority lane
-- ---------------------------------------------------------
CREATE TABLE patients (
    patient_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT    NOT NULL,
    birth_date    TEXT    NOT NULL,                       -- YYYY-MM-DD
    sex           TEXT    NOT NULL CHECK (sex IN ('Male', 'Female')),
    contact_no    TEXT    NOT NULL                        -- family members may share one number
                          CHECK (length(contact_no) = 11 AND contact_no LIKE '09%'),
    address       TEXT    NOT NULL,
    patient_type  TEXT    NOT NULL DEFAULT 'Regular'
                          CHECK (patient_type IN ('Regular', 'PWD', 'Pregnant', 'Senior')),
    account_id    INTEGER,
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (full_name, birth_date),                       -- same person cannot be registered twice
    CHECK (NOT (patient_type = 'Pregnant' AND sex = 'Male')),
    FOREIGN KEY (account_id) REFERENCES users (user_id) ON DELETE SET NULL
);

-- ---------------------------------------------------------
-- VISITS: one queue ticket for a Consultation
--   concern = what the patient wants to have checked (written by the patient / front desk)
--   fee     = consultation fee at the time of the visit (kept even if the fee changes later)
-- ---------------------------------------------------------
CREATE TABLE visits (
    visit_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id      INTEGER NOT NULL,
    visit_date      TEXT    NOT NULL,                     -- YYYY-MM-DD
    ticket_no       TEXT    NOT NULL,                     -- P-001 / R-001
    priority_level  TEXT    NOT NULL DEFAULT 'Regular'
                            CHECK (priority_level IN ('Regular', 'PWD', 'Pregnant', 'Senior', 'Urgent')),
    concern         TEXT    NOT NULL,
    fee             REAL    NOT NULL DEFAULT 0 CHECK (fee >= 0),
    status          TEXT    NOT NULL DEFAULT 'Waiting'
                            CHECK (status IN ('Waiting', 'In Consultation', 'Done', 'Cancelled')),
    notes           TEXT,                                 -- doctor's remarks
    time_in         TEXT    NOT NULL,
    time_served     TEXT,
    time_done       TEXT,
    UNIQUE (visit_date, ticket_no),
    FOREIGN KEY (patient_id) REFERENCES patients (patient_id) ON DELETE RESTRICT
);

CREATE INDEX idx_visits_date_status ON visits (visit_date, status);
CREATE INDEX idx_visits_patient ON visits (patient_id);
CREATE INDEX idx_patients_account ON patients (account_id);
