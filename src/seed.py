"""Generate deterministic fake CRM data into data/crm.db.

Run from anywhere: `python src/seed.py` (or `python seed.py` from src/).
Re-running wipes and rebuilds the database from schema.sql.
"""

import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from faker import Faker

SEED = 42
DB_PATH = Path(__file__).resolve().parent.parent / "data" / "crm.db"
SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"

NUM_COMPANIES = 50
CONTACTS_PER_COMPANY = (2, 4)
DEALS_PER_COMPANY = (1, 3)

STAGES = [
    "prospecting",
    "qualification",
    "proposal",
    "negotiation",
    "closed_won",
    "closed_lost",
]
OPEN_STAGES = ["prospecting", "qualification", "proposal", "negotiation"]

STAGE_PROBABILITY = {
    "prospecting": (0.05, 0.20),
    "qualification": (0.20, 0.40),
    "proposal": (0.40, 0.65),
    "negotiation": (0.65, 0.85),
    "closed_won": (1.0, 1.0),
    "closed_lost": (0.0, 0.0),
}

INDUSTRIES = [
    "Software", "Manufacturing", "Healthcare", "Financial Services",
    "Retail", "Logistics", "Education", "Telecommunications",
    "Energy", "Media & Entertainment", "Real Estate", "Hospitality",
    "Agriculture", "Construction", "Insurance",
]

ACTIVITY_TYPES = ["call", "email", "meeting", "note"]

DEAL_NAME_TEMPLATES = [
    "New Business",
    "Platform Upgrade",
    "Annual Renewal",
    "Expansion - {dept}",
    "Pilot Program",
    "Enterprise Rollout",
    "{dept} Automation Project",
]

DEPARTMENTS = ["Sales", "Marketing", "Operations", "Finance", "IT", "HR", "Support"]


def now():
    return datetime(2026, 8, 9, 12, 0, 0)


def iso(dt):
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def build_deal_name(company_name):
    template = random.choice(DEAL_NAME_TEMPLATES)
    return f"{company_name} {template.format(dept=random.choice(DEPARTMENTS))}"


def make_companies(fake, cursor):
    company_ids = []
    for _ in range(NUM_COMPANIES):
        name = fake.company()
        industry = random.choice(INDUSTRIES)
        website = f"https://{fake.domain_name()}"
        employee_count = random.choice([5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000])
        created_at = iso(now() - timedelta(days=random.randint(30, 900)))
        cursor.execute(
            """INSERT INTO companies (name, industry, website, employee_count, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (name, industry, website, employee_count, created_at),
        )
        company_ids.append(cursor.lastrowid)
    return company_ids


def make_contacts(fake, cursor, company_id, company_created_at):
    contact_ids = []
    n = random.randint(*CONTACTS_PER_COMPANY)
    for _ in range(n):
        first_name = fake.first_name()
        last_name = fake.last_name()
        email = f"{first_name.lower()}.{last_name.lower()}@{fake.domain_name()}"
        phone = fake.phone_number()
        title = fake.job()
        created_at = iso(company_created_at + timedelta(days=random.randint(0, 30)))
        cursor.execute(
            """INSERT INTO contacts (company_id, first_name, last_name, email, phone, title, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (company_id, first_name, last_name, email, phone, title, created_at),
        )
        contact_ids.append(cursor.lastrowid)
    return contact_ids


def make_deal(cursor, company_id, company_name, contact_ids, stage, created_at):
    primary_contact_id = random.choice(contact_ids) if contact_ids else None
    name = build_deal_name(company_name)
    amount = round(random.uniform(2_000, 250_000), 2)
    lo, hi = STAGE_PROBABILITY[stage]
    probability = round(random.uniform(lo, hi), 2)

    if stage in ("closed_won", "closed_lost"):
        expected_close_date = (created_at + timedelta(days=random.randint(20, 90))).strftime("%Y-%m-%d")
        updated_at = iso(created_at + timedelta(days=random.randint(20, 90)))
    else:
        expected_close_date = (now() + timedelta(days=random.randint(10, 120))).strftime("%Y-%m-%d")
        updated_at = iso(created_at + timedelta(days=random.randint(0, 15)))

    cursor.execute(
        """INSERT INTO deals
           (company_id, primary_contact_id, name, stage, amount, probability,
            expected_close_date, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (company_id, primary_contact_id, name, stage, amount, probability,
         expected_close_date, iso(created_at), updated_at),
    )
    return cursor.lastrowid


def make_activities_for_deal(fake, cursor, deal_id, contact_ids, stage, deal_created_at):
    """Populate activities for a deal, deliberately leaving ~35% of open
    deals with no activity at all so find_stale_deals has real data."""
    if stage in ("closed_won", "closed_lost"):
        # Closed deals: a modest activity trail across their lifecycle.
        n = random.randint(2, 5)
        for _ in range(n):
            occurred_at = deal_created_at + timedelta(days=random.randint(0, 60))
            _insert_activity(fake, cursor, deal_id, contact_ids, occurred_at)
        return

    # Open deal: 35% chance of being left stale with zero activity.
    if random.random() < 0.35:
        return

    n = random.randint(1, 4)
    for _ in range(n):
        # Spread across the last 0-30 days; some will still land outside
        # a 14-day staleness window, which is fine and realistic.
        occurred_at = now() - timedelta(days=random.randint(0, 30), hours=random.randint(0, 23))
        _insert_activity(fake, cursor, deal_id, contact_ids, occurred_at)


def _insert_activity(fake, cursor, deal_id, contact_ids, occurred_at):
    activity_type = random.choice(ACTIVITY_TYPES)
    contact_id = random.choice(contact_ids) if contact_ids else None
    summary = fake.sentence(nb_words=10)
    cursor.execute(
        """INSERT INTO activities (deal_id, contact_id, activity_type, summary, occurred_at)
           VALUES (?, ?, ?, ?, ?)""",
        (deal_id, contact_id, activity_type, summary, iso(occurred_at)),
    )


def seed():
    random.seed(SEED)
    fake = Faker()
    Faker.seed(SEED)

    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_PATH.read_text())
    cursor = conn.cursor()

    make_companies(fake, cursor)

    # Re-fetch company name/created_at for downstream generation.
    cursor.execute("SELECT id, name, created_at FROM companies")
    companies = cursor.fetchall()

    for company_id, company_name, company_created_at_str in companies:
        company_created_at = datetime.strptime(company_created_at_str, "%Y-%m-%d %H:%M:%S")
        contact_ids = make_contacts(fake, cursor, company_id, company_created_at)

        n_deals = random.randint(*DEALS_PER_COMPANY)
        for i in range(n_deals):
            # Spread deals across all stages over the run, not just per-company.
            stage = STAGES[(company_id + i) % len(STAGES)] if random.random() < 0.5 else random.choice(STAGES)
            deal_created_at = company_created_at + timedelta(days=random.randint(5, 60))
            deal_id = make_deal(cursor, company_id, company_name, contact_ids, stage, deal_created_at)
            make_activities_for_deal(fake, cursor, deal_id, contact_ids, stage, deal_created_at)

    conn.commit()

    counts = {}
    for table in ("companies", "contacts", "deals", "activities"):
        counts[table] = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    conn.close()

    print(f"Seeded {DB_PATH}")
    for table, count in counts.items():
        print(f"  {table}: {count}")


if __name__ == "__main__":
    seed()
