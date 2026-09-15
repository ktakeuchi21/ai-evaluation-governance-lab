CREATE TABLE documents.patient_records (
    patient_id TEXT PRIMARY KEY CHECK (patient_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT
);
CREATE TABLE documents.documents (
    document_id TEXT PRIMARY KEY CHECK (document_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    patient_id TEXT NOT NULL REFERENCES documents.patient_records(patient_id),
    title VARCHAR(160) NOT NULL,
    content VARCHAR(2000) NOT NULL,
    status TEXT NOT NULL DEFAULT 'available' CHECK (status = 'available'),
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT
);
CREATE INDEX documents_patient_id ON documents.documents(patient_id);
