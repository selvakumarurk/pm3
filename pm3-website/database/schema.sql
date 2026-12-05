-- PM3 Constructions & Contractors : database schema (SQLite)
-- Written to be easily portable to MySQL (swap AUTOINCREMENT -> AUTO_INCREMENT, etc.)

CREATE TABLE IF NOT EXISTS admins (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    full_name     TEXT,
    created_at    TEXT    NOT NULL,
    last_login    TEXT
);

CREATE TABLE IF NOT EXISTS customers (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT NOT NULL UNIQUE,
    email      TEXT,
    notes      TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS services (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    slug        TEXT    NOT NULL UNIQUE,
    title       TEXT    NOT NULL,
    icon        TEXT    NOT NULL DEFAULT 'civil',      -- wind | civil | electrical | em
    short_desc  TEXT    NOT NULL,
    long_desc   TEXT,
    points      TEXT,                                  -- one bullet per line
    is_active   INTEGER NOT NULL DEFAULT 1,
    sort_order  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS enquiries (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    enquiry_id       TEXT    NOT NULL UNIQUE,
    customer_id      INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    service_id       INTEGER REFERENCES services(id) ON DELETE SET NULL,
    service_name     TEXT    NOT NULL,
    project_location TEXT    NOT NULL,
    project_type     TEXT    NOT NULL,
    description      TEXT    NOT NULL,
    budget           TEXT,
    contact_method   TEXT    NOT NULL,
    document_path    TEXT,
    document_name    TEXT,
    status           TEXT    NOT NULL DEFAULT 'New'
                     CHECK (status IN ('New','Pending','Contacted','Completed')),
    admin_notes      TEXT,
    ip_address       TEXT,
    created_at       TEXT    NOT NULL,
    updated_at       TEXT    NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_enquiries_status  ON enquiries(status);
CREATE INDEX IF NOT EXISTS idx_enquiries_created ON enquiries(created_at);

CREATE TABLE IF NOT EXISTS projects (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    title        TEXT    NOT NULL,
    location     TEXT    NOT NULL,
    category     TEXT    NOT NULL,                     -- service slug
    short_desc   TEXT    NOT NULL,
    details      TEXT,
    status       TEXT    NOT NULL DEFAULT 'Completed'  CHECK (status IN ('Completed','Ongoing')),
    completed_on TEXT,                                 -- free text e.g. "March 2026"
    is_featured  INTEGER NOT NULL DEFAULT 0,
    is_sample    INTEGER NOT NULL DEFAULT 0,
    is_published INTEGER NOT NULL DEFAULT 1,
    created_at   TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS project_images (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    filename   TEXT    NOT NULL,
    caption    TEXT,
    is_cover   INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT NOT NULL,
    phone      TEXT,
    email      TEXT,
    subject    TEXT,
    message    TEXT NOT NULL,
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
