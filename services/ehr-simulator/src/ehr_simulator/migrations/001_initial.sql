CREATE TABLE ehr.patients (
    patient_id TEXT PRIMARY KEY CHECK (patient_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    first_name VARCHAR(80) NOT NULL,
    last_name VARCHAR(80) NOT NULL,
    date_of_birth DATE NOT NULL,
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT
);
