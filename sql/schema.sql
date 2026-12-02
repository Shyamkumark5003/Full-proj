-- Policy chunks with embeddings. Safe to run more than once.
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS policy_chunks (
    id             BIGSERIAL PRIMARY KEY,
    doc_id         TEXT NOT NULL,
    title          TEXT NOT NULL,
    version        TEXT NOT NULL,
    effective_date DATE NOT NULL,
    access_level   TEXT NOT NULL CHECK (access_level IN ('employee', 'manager')),
    section_no     INT NOT NULL,
    section_title  TEXT NOT NULL,
    chunk_text     TEXT NOT NULL,
    embedding      vector(384) NOT NULL,
    UNIQUE (doc_id, version, section_no)
);

CREATE INDEX IF NOT EXISTS policy_chunks_access_idx ON policy_chunks (access_level);

-- No vector index on purpose: with about 80 chunks an exact scan is fast,
-- and it always honours the access_level filter.

-- Leave requests. Status changes (approve / reject) are added in Step 6.
CREATE TABLE IF NOT EXISTS leave_requests (
    id              BIGSERIAL PRIMARY KEY,
    employee_id     TEXT NOT NULL,
    manager_id      TEXT NOT NULL,
    leave_type      TEXT NOT NULL CHECK (leave_type IN ('earned', 'casual', 'sick')),
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    working_days    INT NOT NULL CHECK (working_days > 0),
    reason          TEXT NOT NULL,
    status          TEXT NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('pending', 'approved', 'rejected')),
    decision_reason TEXT,
    decided_by      TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    decided_at      TIMESTAMPTZ,
    CHECK (end_date >= start_date)
);

CREATE INDEX IF NOT EXISTS leave_requests_employee_idx ON leave_requests (employee_id);
CREATE INDEX IF NOT EXISTS leave_requests_manager_idx ON leave_requests (manager_id, status);

-- Audit trail. The trigger records every leave request creation and every status change,
-- whichever code path made the change.
CREATE TABLE IF NOT EXISTS audit_events (
    id          BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id    TEXT NOT NULL,
    action      TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id   TEXT NOT NULL,
    details     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS audit_events_target_idx ON audit_events (target_type, target_id);

CREATE OR REPLACE FUNCTION log_leave_request_change() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_events (actor_id, action, target_type, target_id, details)
        VALUES (NEW.employee_id, 'leave_request_created', 'leave_request', NEW.id::text,
                jsonb_build_object('manager_id', NEW.manager_id,
                                   'leave_type', NEW.leave_type,
                                   'start_date', NEW.start_date,
                                   'end_date', NEW.end_date,
                                   'working_days', NEW.working_days));
    ELSIF NEW.status <> OLD.status THEN
        INSERT INTO audit_events (actor_id, action, target_type, target_id, details)
        VALUES (COALESCE(NEW.decided_by, 'unknown'), 'leave_request_' || NEW.status,
                'leave_request', NEW.id::text,
                jsonb_build_object('employee_id', NEW.employee_id,
                                   'decision_reason', NEW.decision_reason));
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS leave_request_audit ON leave_requests;
CREATE TRIGGER leave_request_audit
AFTER INSERT OR UPDATE ON leave_requests
FOR EACH ROW EXECUTE FUNCTION log_leave_request_change();

-- Audit trail. The trigger records every leave request creation and every status change,
-- whichever code path made the change.
CREATE TABLE IF NOT EXISTS audit_events (
    id          BIGSERIAL PRIMARY KEY,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    actor_id    TEXT NOT NULL,
    action      TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id   TEXT NOT NULL,
    details     JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS audit_events_target_idx ON audit_events (target_type, target_id);

CREATE OR REPLACE FUNCTION log_leave_request_change() RETURNS trigger AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO audit_events (actor_id, action, target_type, target_id, details)
        VALUES (NEW.employee_id, 'leave_request_created', 'leave_request', NEW.id::text,
                jsonb_build_object('manager_id', NEW.manager_id,
                                   'leave_type', NEW.leave_type,
                                   'start_date', NEW.start_date,
                                   'end_date', NEW.end_date,
                                   'working_days', NEW.working_days));
    ELSIF NEW.status <> OLD.status THEN
        INSERT INTO audit_events (actor_id, action, target_type, target_id, details)
        VALUES (COALESCE(NEW.decided_by, 'unknown'), 'leave_request_' || NEW.status,
                'leave_request', NEW.id::text,
                jsonb_build_object('employee_id', NEW.employee_id,
                                   'decision_reason', NEW.decision_reason));
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS leave_request_audit ON leave_requests;
CREATE TRIGGER leave_request_audit
AFTER INSERT OR UPDATE ON leave_requests
FOR EACH ROW EXECUTE FUNCTION log_leave_request_change();

-- In-app notifications, written by the n8n workflow and read in the UI.
CREATE TABLE IF NOT EXISTS notifications (
    id           BIGSERIAL PRIMARY KEY,
    recipient_id TEXT NOT NULL,
    request_id   BIGINT,
    message      TEXT NOT NULL,
    is_read      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS notifications_recipient_idx ON notifications (recipient_id, is_read);
