"""
Upsert loading logic.

Owner: Member 4 (Database / Loading)

Takes cleaned records (dicts, as produced by Member 3's transformation
step) and loads them into Postgres. "Upsert" = insert new rows, and for
rows that already exist (matched on source + source_id), update them
in place instead of erroring or duplicating.

Uses SQLAlchemy's Postgres-specific `insert().on_conflict_do_update`,
which compiles to a single atomic `INSERT ... ON CONFLICT ... DO UPDATE`
statement per batch -- much faster than "SELECT then INSERT-or-UPDATE"
and race-free under concurrent loads.
"""

from typing import Iterable, Mapping, Sequence

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from models import Customer, Transaction

REQUIRED_CUSTOMER_FIELDS = {"source", "source_id"}
REQUIRED_TRANSACTION_FIELDS = {
    "source",
    "source_id",
    "customer_source",
    "customer_source_id",
    "amount",
}


def _validate_records(records: Sequence[Mapping], required_fields: set, label: str):
    for i, record in enumerate(records):
        missing = required_fields - record.keys()
        if missing:
            raise ValueError(
                f"{label} record at index {i} is missing required field(s): "
                f"{sorted(missing)} -- record was: {record}"
            )


def upsert_customers(session: Session, records: Iterable[Mapping]) -> int:
    """
    Insert or update customer records.

    `records` is an iterable of dicts with keys matching Customer columns,
    e.g.:
        {
            "source": "stripe",
            "source_id": "cus_ABC123",
            "name": "Jane Doe",
            "email": "jane@example.com",
            "company": "Acme Inc",
            "source_created_at": datetime(...),
        }

    Returns the number of records processed (not necessarily the number
    of rows changed, since Postgres upserts don't report that directly
    without extra RETURNING logic).
    """
    records = list(records)
    if not records:
        return 0

    _validate_records(records, REQUIRED_CUSTOMER_FIELDS, "Customer")

    stmt = pg_insert(Customer).values(records)

    update_columns = {
        col.name: getattr(stmt.excluded, col.name)
        for col in Customer.__table__.columns
        if col.name not in ("source", "source_id", "loaded_at")
    }

    stmt = stmt.on_conflict_do_update(
        index_elements=["source", "source_id"],
        set_=update_columns,
    )

    session.execute(stmt)
    return len(records)


def upsert_transactions(session: Session, records: Iterable[Mapping]) -> int:
    """
    Insert or update transaction records. See `upsert_customers` for the
    general pattern; shape of each record mirrors the Transaction model,
    e.g.:
        {
            "source": "stripe",
            "source_id": "ch_ABC123",
            "customer_source": "stripe",
            "customer_source_id": "cus_ABC123",
            "amount": 49.99,
            "currency": "usd",
            "status": "succeeded",
            "source_created_at": datetime(...),
        }

    Note: the referenced customer (customer_source, customer_source_id)
    must already exist in the customers table -- load customers first.
    """
    records = list(records)
    if not records:
        return 0

    _validate_records(records, REQUIRED_TRANSACTION_FIELDS, "Transaction")

    stmt = pg_insert(Transaction).values(records)

    update_columns = {
        col.name: getattr(stmt.excluded, col.name)
        for col in Transaction.__table__.columns
        if col.name not in ("source", "source_id", "loaded_at")
    }

    stmt = stmt.on_conflict_do_update(
        index_elements=["source", "source_id"],
        set_=update_columns,
    )

    session.execute(stmt)
    return len(records)


def load_batch(session: Session, customers: Sequence[Mapping], transactions: Sequence[Mapping]):
    """
    Convenience entry point for the pipeline: load a batch of customers
    THEN their transactions in the same transaction, so a foreign-key
    failure rolls back both. This is the function the pipeline (Airflow
    task / CI job) should call.
    """
    n_customers = upsert_customers(session, customers)
    n_transactions = upsert_transactions(session, transactions)
    return {"customers_loaded": n_customers, "transactions_loaded": n_transactions}
