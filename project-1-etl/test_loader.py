"""
Tests for the upsert loader.

Requires a real Postgres instance (upsert uses Postgres-specific
ON CONFLICT syntax, so SQLite/mocks won't exercise the real path).

Set DATABASE_URL to point at a scratch/test database before running,
e.g.:
    export DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/etl_db
    pytest tests/ -v

Each test wraps its work in a transaction that's rolled back afterward,
so tests don't leave junk data behind or interfere with each other.
"""

import os
import sys
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from models import Base, Customer, Transaction
from loader import upsert_customers, upsert_transactions, load_batch

TEST_DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg2://postgres:postgres@localhost:5432/etl_db"
)


@pytest.fixture(scope="module")
def engine():
    eng = create_engine(TEST_DATABASE_URL, future=True)
    Base.metadata.create_all(eng)
    yield eng
    Base.metadata.drop_all(eng)
    eng.dispose()


@pytest.fixture
def session(engine):
    """Each test gets a fresh session wrapped in a transaction that's
    rolled back at the end, so tests are isolated and non-destructive."""
    connection = engine.connect()
    trans = connection.begin()
    Session = sessionmaker(bind=connection, future=True)
    sess = Session()
    yield sess
    sess.close()
    trans.rollback()
    connection.close()


def make_customer(source="stripe", source_id="cus_TEST1", **overrides):
    base = {
        "source": source,
        "source_id": source_id,
        "name": "Jane Doe",
        "email": "jane@example.com",
        "company": "Acme Inc",
        "source_created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
    }
    base.update(overrides)
    return base


def make_transaction(source="stripe", source_id="ch_TEST1", cust_source_id="cus_TEST1", **overrides):
    base = {
        "source": source,
        "source_id": source_id,
        "customer_source": "stripe",
        "customer_source_id": cust_source_id,
        "amount": 49.99,
        "currency": "usd",
        "status": "succeeded",
        "source_created_at": datetime(2026, 1, 1, tzinfo=timezone.utc),
    }
    base.update(overrides)
    return base


class TestUpsertCustomers:
    def test_insert_new_customer(self, session):
        n = upsert_customers(session, [make_customer()])
        assert n == 1
        row = session.get(Customer, ("stripe", "cus_TEST1"))
        assert row.email == "jane@example.com"

    def test_upsert_updates_existing_row_not_duplicate(self, session):
        upsert_customers(session, [make_customer(name="Jane Doe")])
        upsert_customers(session, [make_customer(name="Jane D. Smith")])

        rows = session.execute(select(Customer)).scalars().all()
        assert len(rows) == 1  # no duplicate row
        assert rows[0].name == "Jane D. Smith"  # value was updated

    def test_different_sources_same_source_id_are_distinct(self, session):
        upsert_customers(
            session,
            [
                make_customer(source="stripe", source_id="X1", name="Stripe Jane"),
                make_customer(source="salesforce", source_id="X1", name="SF Jane"),
            ],
        )
        rows = session.execute(select(Customer)).scalars().all()
        assert len(rows) == 2

    def test_empty_batch_is_a_noop(self, session):
        assert upsert_customers(session, []) == 0

    def test_missing_required_field_raises(self, session):
        bad_record = {"source": "stripe"}  # missing source_id
        with pytest.raises(ValueError, match="source_id"):
            upsert_customers(session, [bad_record])


class TestUpsertTransactions:
    def test_insert_and_update_transaction(self, session):
        upsert_customers(session, [make_customer()])
        upsert_transactions(session, [make_transaction(status="pending")])
        upsert_transactions(session, [make_transaction(status="succeeded")])

        rows = session.execute(select(Transaction)).scalars().all()
        assert len(rows) == 1
        assert rows[0].status == "succeeded"

    def test_transaction_requires_valid_customer_fk(self, session):
        # No customer with cus_GHOST was ever loaded.
        with pytest.raises(Exception):
            upsert_transactions(session, [make_transaction(cust_source_id="cus_GHOST")])
            session.flush()


class TestLoadBatch:
    def test_load_batch_loads_customers_then_transactions(self, session):
        result = load_batch(
            session,
            customers=[make_customer()],
            transactions=[make_transaction()],
        )
        assert result == {"customers_loaded": 1, "transactions_loaded": 1}

        cust = session.get(Customer, ("stripe", "cus_TEST1"))
        txn = session.get(Transaction, ("stripe", "ch_TEST1"))
        assert cust is not None
        assert txn is not None
        assert txn.customer_source_id == cust.source_id
