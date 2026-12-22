-- WARNING: this resets the tables. Fine for development.
DROP TABLE IF EXISTS alerts, access_logs, patients, staff CASCADE;

CREATE TABLE staff (
    staff_id    SERIAL PRIMARY KEY,
    full_name   TEXT NOT NULL,
    surname     TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('doctor','nurse','receptionist','admin','security_officer')),
    department  TEXT NOT NULL,
    shift       TEXT NOT NULL CHECK (shift IN ('day','evening','night')),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE patients (
    patient_id  SERIAL PRIMARY KEY,
    full_name   TEXT NOT NULL,
    surname     TEXT NOT NULL,
    department  TEXT NOT NULL,
    is_vip      BOOLEAN NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE access_logs (
    log_id          BIGSERIAL PRIMARY KEY,
    staff_id        INT NOT NULL REFERENCES staff(staff_id),
    patient_id      INT NOT NULL REFERENCES patients(patient_id),
    action          TEXT NOT NULL CHECK (action IN ('view','edit','print','export')),
    accessed_at     TIMESTAMPTZ NOT NULL,
    ip_address      TEXT,
    is_emergency    BOOLEAN NOT NULL DEFAULT FALSE,
    snooping_label  BOOLEAN NOT NULL DEFAULT FALSE,
    snooping_type   TEXT,
    prev_hash       TEXT,
    log_hash        TEXT
);

CREATE TABLE alerts (
    alert_id     SERIAL PRIMARY KEY,
    log_id       BIGINT NOT NULL REFERENCES access_logs(log_id),
    risk_score   INT NOT NULL CHECK (risk_score BETWEEN 0 AND 100),
    reason       TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open','confirmed','false_alarm')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    reviewed_at  TIMESTAMPTZ
);

CREATE INDEX idx_logs_staff_time ON access_logs (staff_id, accessed_at);
CREATE INDEX idx_logs_patient    ON access_logs (patient_id);
CREATE INDEX idx_logs_time       ON access_logs (accessed_at);
CREATE INDEX idx_alerts_status   ON alerts (status);

ALTER TABLE staff       ENABLE ROW LEVEL SECURITY;
ALTER TABLE patients    ENABLE ROW LEVEL SECURITY;
ALTER TABLE access_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE alerts      ENABLE ROW LEVEL SECURITY;