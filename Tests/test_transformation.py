import json

from src.transformation.transform import (
    clean_text,
    clean_email,
    normalize_currency,
    normalize_customer_status,
    normalize_transaction_status,
    stripe_timestamp_to_utc,
    salesforce_datetime_to_utc,
    transform_stripe,
    transform_salesforce,
)


# ============================================================
# TEST 1 — TEXT CLEANING
# ============================================================

def test_clean_text():
    assert clean_text("   Alice Johnson   ") == "Alice Johnson"


def test_empty_text_becomes_none():
    assert clean_text("") is None


def test_none_text():
    assert clean_text(None) is None


# ============================================================
# TEST 2 — EMAIL CLEANING
# ============================================================

def test_clean_email():
    assert (
        clean_email("  ALICE.JOHNSON@Example.COM ")
        == "alice.johnson@example.com"
    )


def test_email_with_spaces():
    assert (
        clean_email("david.kumar @ example.com")
        == "david.kumar@example.com"
    )


def test_missing_email():
    assert clean_email(None) is None


# ============================================================
# TEST 3 — CURRENCY STANDARDIZATION
# ============================================================

def test_currency_normalization():
    assert normalize_currency("usd") == "USD"


def test_currency_uppercase():
    assert normalize_currency("eUr") == "EUR"


def test_missing_currency():
    assert normalize_currency(None) == "UNKNOWN"


# ============================================================
# TEST 4 — CUSTOMER STATUS
# ============================================================

def test_customer_status():
    assert (
        normalize_customer_status("ACTIVE")
        == "active"
    )


def test_customer_inactive_status():
    assert (
        normalize_customer_status("Inactive")
        == "inactive"
    )


def test_customer_prospect_status():
    assert (
        normalize_customer_status("Prospect")
        == "prospect"
    )


# ============================================================
# TEST 5 — TRANSACTION STATUS
# ============================================================

def test_succeeded_status():
    assert (
        normalize_transaction_status("succeeded")
        == "completed"
    )


def test_closed_won_status():
    assert (
        normalize_transaction_status("Closed Won")
        == "completed"
    )


def test_failed_status():
    assert (
        normalize_transaction_status("failed")
        == "failed"
    )


def test_pending_status():
    assert (
        normalize_transaction_status("pending")
        == "pending"
    )


def test_negotiation_status():
    assert (
        normalize_transaction_status("Negotiation")
        == "open"
    )


# ============================================================
# TEST 6 — DATE/TIME TRANSFORMATION
# ============================================================

def test_stripe_timestamp_conversion():

    result = stripe_timestamp_to_utc(
        1727348129
    )

    assert result.endswith("+00:00")


def test_salesforce_datetime_conversion():

    result = salesforce_datetime_to_utc(
        "2024-09-10T11:15:30.000+0000"
    )

    assert result.endswith("+00:00")


# ============================================================
# TEST 7 — STRIPE TRANSFORMATION
# ============================================================

def test_stripe_transformation():

    raw_data = {
        "customers": [
            {
                "id": "cus_TEST_001",
                "created": 1727348129,
                "email": " TEST@EXAMPLE.COM ",
                "name": " Test User ",
                "phone": None,
                "delinquent": False,
                "address": {
                    "country": "US"
                },
                "metadata": {
                    "company": "Test Company"
                }
            }
        ],

        "charges": [
            {
                "id": "ch_TEST_001",
                "customer": "cus_TEST_001",
                "created": 1729001000,
                "amount": 125000,
                "currency": "usd",
                "status": "succeeded"
            }
        ]
    }

    customers, transactions = transform_stripe(
        raw_data
    )

    # Customer checks
    assert len(customers) == 1

    assert (
        customers[0]["email"]
        == "test@example.com"
    )

    assert (
        customers[0]["name"]
        == "Test User"
    )

    assert (
        customers[0]["company"]
        == "Test Company"
    )

    assert (
        customers[0]["customer_status"]
        == "active"
    )

    # Transaction checks
    assert len(transactions) == 1

    # 125000 cents = 1250.00
    assert (
        transactions[0]["amount"]
        == 1250.00
    )

    assert (
        transactions[0]["currency"]
        == "USD"
    )

    assert (
        transactions[0]["status"]
        == "completed"
    )


# ============================================================
# TEST 8 — SALESFORCE TRANSFORMATION
# ============================================================

def test_salesforce_transformation():

    raw_data = {
        "contacts": [
            {
                "Id": "003TEST001",
                "FirstName": "  Priya ",
                "LastName": "Sharma ",
                "Email": " PRIYA@EXAMPLE.COM ",
                "Phone": None,
                "MailingAddress": {
                    "country": "IN"
                },
                "Account": {
                    "Name": "Test Systems"
                },
                "CreatedDate":
                    "2024-10-01T08:22:11.000+0000",
                "Status__c": "ACTIVE"
            }
        ],

        "opportunities": [
            {
                "Id": "006TEST001",
                "Name": "Test Opportunity",
                "AccountId": "001TEST001",
                "ContactId": "003TEST001",
                "Amount": 87500,
                "CurrencyIsoCode": "EUR",
                "StageName": "Negotiation",
                "Probability": 70,
                "CloseDate": "2025-02-28",
                "CreatedDate":
                    "2024-10-05T10:30:00.000+0000"
            }
        ]
    }

    customers, transactions = (
        transform_salesforce(raw_data)
    )

    # Customer checks
    assert len(customers) == 1

    assert (
        customers[0]["name"]
        == "Priya Sharma"
    )

    assert (
        customers[0]["email"]
        == "priya@example.com"
    )

    assert (
        customers[0]["company"]
        == "Test Systems"
    )

    assert (
        customers[0]["country"]
        == "IN"
    )

    assert (
        customers[0]["customer_status"]
        == "active"
    )

    # Transaction checks
    assert len(transactions) == 1

    assert (
        transactions[0]["amount"]
        == 87500
    )

    assert (
        transactions[0]["currency"]
        == "EUR"
    )

    assert (
        transactions[0]["status"]
        == "open"
    )


# ============================================================
# TEST 9 — UNIFIED SCHEMA
# ============================================================

def test_unified_customer_fields():

    raw_data = {
        "customers": [],
        "charges": []
    }

    customers, transactions = transform_stripe(
        raw_data
    )

    assert customers == []
    assert transactions == []