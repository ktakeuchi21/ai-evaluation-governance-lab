CREATE TABLE communications.messages (
    message_id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    case_id UUID,
    recipient_id TEXT NOT NULL CHECK (recipient_id ~ '^syn-[a-z0-9][a-z0-9-]{0,63}$'),
    channel TEXT NOT NULL DEFAULT 'synthetic' CHECK (channel = 'synthetic'),
    body VARCHAR(2000) NOT NULL CHECK (length(body) > 0),
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'recorded' CHECK (status = 'recorded'),
    delivered BOOLEAN NOT NULL DEFAULT FALSE CHECK (NOT delivered),
    synthetic BOOLEAN NOT NULL DEFAULT TRUE CHECK (synthetic),
    fixture_version TEXT
);
CREATE INDEX messages_case_id ON communications.messages(case_id);
