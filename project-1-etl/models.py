"""
Unified database schema for the pipeline.

Design notes
------------
Both Stripe and Salesforce describe "people who pay you" and "things they
paid for", so we normalize both sources into two tables:

  customers    -> Stripe Customer objects + Salesforce Contact/Account
  transactions -> Stripe Charges/Invoices + Salesforce Opportunities

Every row carries a `source` column so we always know which system a
record originally came from, and a `source_id` which is the ID that
system uses (Stripe's `cus_...`, Salesforce's 18-char Id, etc).

The primary key for upserts is (source, source_id) — NOT an autoincrement
integer — because the whole point of upsert is "if we already loaded this
Stripe/Salesforce record, update it instead of duplicating it."
"""

from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    String,
    Numeric,
    DateTime,
    ForeignKeyConstraint,
    Index,
    func,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


def utcnow():
    return datetime.now(timezone.utc)


class Customer(Base):
    """A customer/contact, unified from Stripe and Salesforce."""

    __tablename__ = "customers"

    # Composite natural key -> this is what upsert conflicts on.
    source = Column(String(32), primary_key=True)      # 'stripe' | 'salesforce'
    source_id = Column(String(64), primary_key=True)    # e.g. 'cus_ABC123'

    name = Column(String(255))
    email = Column(String(255))
    company = Column(String(255))

    # When the record was created in the *source* system.
    source_created_at = Column(DateTime(timezone=True))

    # Bookkeeping for our own pipeline.
    loaded_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=utcnow
    )

    __table_args__ = (
        Index("ix_customers_email", "email"),
    )

    def __repr__(self):
        return f"<Customer {self.source}:{self.source_id} {self.email!r}>"


class Transaction(Base):
    """A payment/opportunity, unified from Stripe and Salesforce."""

    __tablename__ = "transactions"

    source = Column(String(32), primary_key=True)      # 'stripe' | 'salesforce'
    source_id = Column(String(64), primary_key=True)    # e.g. 'ch_ABC123'

    # References a customer from the SAME source system.
    customer_source = Column(String(32), nullable=False)
    customer_source_id = Column(String(64), nullable=False)

    amount = Column(Numeric(12, 2), nullable=False)
    currency = Column(String(8), nullable=False, default="usd")
    status = Column(String(32))  # e.g. succeeded, refunded, closed_won

    source_created_at = Column(DateTime(timezone=True))

    loaded_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=utcnow
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["customer_source", "customer_source_id"],
            ["customers.source", "customers.source_id"],
            name="fk_transaction_customer",
        ),
        Index("ix_transactions_customer", "customer_source", "customer_source_id"),
        Index("ix_transactions_status", "status"),
    )

    def __repr__(self):
        return f"<Transaction {self.source}:{self.source_id} {self.amount} {self.currency}>"
