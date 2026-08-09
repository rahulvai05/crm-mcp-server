-- CRM schema: companies, contacts, deals, activities

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS activities;
DROP TABLE IF EXISTS deals;
DROP TABLE IF EXISTS contacts;
DROP TABLE IF EXISTS companies;

CREATE TABLE companies (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL,
    industry        TEXT,
    website         TEXT,
    employee_count  INTEGER,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE contacts (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id      INTEGER NOT NULL REFERENCES companies(id),
    first_name      TEXT NOT NULL,
    last_name       TEXT NOT NULL,
    email           TEXT,
    phone           TEXT,
    title           TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE deals (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id           INTEGER NOT NULL REFERENCES companies(id),
    primary_contact_id   INTEGER REFERENCES contacts(id),
    name                 TEXT NOT NULL,
    stage                TEXT NOT NULL CHECK (stage IN (
                             'prospecting', 'qualification', 'proposal',
                             'negotiation', 'closed_won', 'closed_lost'
                         )),
    amount               REAL NOT NULL,
    probability          REAL NOT NULL DEFAULT 0,
    expected_close_date  TEXT,
    created_at           TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at           TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE activities (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    deal_id         INTEGER NOT NULL REFERENCES deals(id),
    contact_id      INTEGER REFERENCES contacts(id),
    activity_type   TEXT NOT NULL CHECK (activity_type IN (
                        'call', 'email', 'meeting', 'note'
                    )),
    summary         TEXT,
    occurred_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX idx_contacts_company_id ON contacts(company_id);
CREATE INDEX idx_deals_company_id ON deals(company_id);
CREATE INDEX idx_deals_stage ON deals(stage);
CREATE INDEX idx_activities_deal_id ON activities(deal_id);
CREATE INDEX idx_activities_occurred_at ON activities(occurred_at);
