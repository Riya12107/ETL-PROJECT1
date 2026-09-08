import json
from pathlib import Path

import pandas as pd
from pydantic import BaseModel, Field, ValidationError


# ============================================================
# 1. PROJECT PATHS
# ============================================================

# Goes from:
# ETL Transformation/src/transformation/transform.py
#
# back to:
# ETL Transformation/

BASE_DIR = Path(__file__).resolve().parents[2]

STRIPE_FILE = BASE_DIR / "Sample Data" / "stripe_raw.json"
SALESFORCE_FILE = BASE_DIR / "Sample Data" / "salesforce_raw.json"


# ============================================================
# 2. UNIFIED DATA SCHEMAS
# ============================================================

class UnifiedCustomer(BaseModel):
    source: str
    source_id: str
    name: str
    email: str | None = None
    company: str
    phone: str | None = None
    country: str | None = None
    source_created_at: str
    customer_status: str


class UnifiedTransaction(BaseModel):
    source: str
    source_id: str
    customer_source_id: str | None = None
    amount: float = Field(ge=0)
    currency: str
    status: str
    source_created_at: str


# ============================================================
# 3. COMMON CLEANING FUNCTIONS
# ============================================================

def clean_text(value):
    """
    Remove unnecessary spaces.
    Convert empty values to None.
    """

    if value is None:
        return None

    value = str(value).strip()

    if value == "":
        return None

    return value


def clean_email(value):
    """
    Clean and standardize email addresses.

    Example:
        '  JOHN @ Example.COM '
        becomes
        'john@example.com'
    """

    value = clean_text(value)

    if not value:
        return None

    value = value.replace(" ", "")
    value = value.lower()

    return value


def normalize_currency(value):
    """
    Convert currency codes to uppercase.

    usd -> USD
    eur -> EUR
    gbp -> GBP
    """

    value = clean_text(value)

    if not value:
        return "UNKNOWN"

    return value.upper()


def normalize_customer_status(value):
    """
    Standardize customer status values.
    """

    value = clean_text(value)

    if not value:
        return "unknown"

    mapping = {
        "active": "active",
        "inactive": "inactive",
        "prospect": "prospect",
        "delinquent": "delinquent"
    }

    return mapping.get(
        value.lower(),
        value.lower()
    )


def normalize_transaction_status(value):
    """
    Convert source-specific transaction/status values
    into common statuses.
    """

    value = clean_text(value)

    if not value:
        return "unknown"

    mapping = {
        "succeeded": "completed",
        "paid": "completed",
        "closed won": "completed",

        "pending": "pending",

        "failed": "failed",

        "closed lost": "lost",

        "negotiation": "open",
        "prospecting": "open"
    }

    return mapping.get(
        value.lower(),
        value.lower()
    )


# ============================================================
# 4. DATE/TIME STANDARDIZATION
# ============================================================

def stripe_timestamp_to_utc(timestamp):
    """
    Stripe provides Unix timestamps.

    Convert them to UTC ISO datetime.
    """

    return pd.to_datetime(
        timestamp,
        unit="s",
        utc=True
    ).isoformat()


def salesforce_datetime_to_utc(value):
    """
    Salesforce provides datetime strings.

    Convert them to UTC ISO datetime.
    """

    return pd.to_datetime(
        value,
        utc=True
    ).isoformat()


# ============================================================
# 5. STRIPE TRANSFORMATION
# ============================================================

def transform_stripe(raw_data):

    customers = []
    transactions = []

    # --------------------------------------------------------
    # STRIPE CUSTOMERS
    # --------------------------------------------------------

    for record in raw_data.get("customers", []):

        address = record.get("address") or {}
        metadata = record.get("metadata") or {}

        name = clean_text(
            record.get("name")
        )

        if not name:
            name = "Unknown"

        customer = {
            "source": "stripe",

            "source_id": clean_text(
                record.get("id")
            ),

            "name": name,

            "email": clean_email(
                record.get("email")
            ),

            "company": clean_text(
                metadata.get("company")
            ) or "Unknown",

            "phone": clean_text(
                record.get("phone")
            ),

            "country": clean_text(
                address.get("country")
            ),

            "source_created_at":
                stripe_timestamp_to_utc(
                    record.get("created")
                ),

            "customer_status":
                "delinquent"
                if record.get("delinquent")
                else "active"
        }

        customers.append(customer)

    # --------------------------------------------------------
    # STRIPE CHARGES
    # --------------------------------------------------------

    for record in raw_data.get("charges", []):

        # Stripe stores money in the smallest currency unit.
        #
        # Example:
        # 125000 cents = 1250.00 USD

        amount = float(
            record.get("amount") or 0
        ) / 100

        transaction = {
            "source": "stripe",

            "source_id": clean_text(
                record.get("id")
            ),

            "customer_source_id": clean_text(
                record.get("customer")
            ),

            "amount": amount,

            "currency": normalize_currency(
                record.get("currency")
            ),

            "status":
                normalize_transaction_status(
                    record.get("status")
                ),

            "source_created_at":
                stripe_timestamp_to_utc(
                    record.get("created")
                )
        }

        transactions.append(transaction)

    return customers, transactions


# ============================================================
# 6. SALESFORCE TRANSFORMATION
# ============================================================

def transform_salesforce(raw_data):

    customers = []
    transactions = []

    # --------------------------------------------------------
    # SALESFORCE CONTACTS
    # --------------------------------------------------------

    for record in raw_data.get("contacts", []):

        account = record.get("Account") or {}
        address = record.get("MailingAddress") or {}

        first_name = clean_text(
            record.get("FirstName")
        )

        last_name = clean_text(
            record.get("LastName")
        )

        # Combine FirstName + LastName
        name_parts = [
            value
            for value in [first_name, last_name]
            if value
        ]

        name = " ".join(name_parts)

        if not name:
            name = "Unknown"

        customer = {
            "source": "salesforce",

            "source_id": clean_text(
                record.get("Id")
            ),

            "name": name,

            "email": clean_email(
                record.get("Email")
            ),

            "company": clean_text(
                account.get("Name")
            ) or "Unknown",

            "phone": clean_text(
                record.get("Phone")
            ),

            "country": clean_text(
                address.get("country")
            ),

            "source_created_at":
                salesforce_datetime_to_utc(
                    record.get("CreatedDate")
                ),

            "customer_status":
                normalize_customer_status(
                    record.get("Status__c")
                )
        }

        customers.append(customer)

    # --------------------------------------------------------
    # SALESFORCE OPPORTUNITIES
    # --------------------------------------------------------

    for record in raw_data.get("opportunities", []):

        # Salesforce Amount is already a normal decimal amount.

        amount = float(
            record.get("Amount") or 0
        )

        transaction = {
            "source": "salesforce",

            "source_id": clean_text(
                record.get("Id")
            ),

            "customer_source_id": clean_text(
                record.get("ContactId")
            ),

            "amount": amount,

            "currency": normalize_currency(
                record.get("CurrencyIsoCode")
            ),

            "status":
                normalize_transaction_status(
                    record.get("StageName")
                ),

            "source_created_at":
                salesforce_datetime_to_utc(
                    record.get("CreatedDate")
                )
        }

        transactions.append(transaction)

    return customers, transactions


# ============================================================
# 7. PYDANTIC VALIDATION
# ============================================================

def validate_customers(customers):

    valid_customers = []

    for record in customers:

        try:

            validated = UnifiedCustomer(
                **record
            )

            valid_customers.append(
                validated.model_dump()
            )

        except ValidationError as error:

            print("\nCustomer validation failed:")
            print(error)

    return valid_customers


def validate_transactions(transactions):

    valid_transactions = []

    for record in transactions:

        try:

            validated = UnifiedTransaction(
                **record
            )

            valid_transactions.append(
                validated.model_dump()
            )

        except ValidationError as error:

            print("\nTransaction validation failed:")
            print(error)

    return valid_transactions


# ============================================================
# 8. MAIN TRANSFORMATION PIPELINE
# ============================================================

def main():

    # --------------------------------------------------------
    # READ STRIPE RAW DATA
    # --------------------------------------------------------

    with open(
        STRIPE_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        stripe_data = json.load(file)

    # --------------------------------------------------------
    # READ SALESFORCE RAW DATA
    # --------------------------------------------------------

    with open(
        SALESFORCE_FILE,
        "r",
        encoding="utf-8"
    ) as file:

        salesforce_data = json.load(file)

    # --------------------------------------------------------
    # TRANSFORM STRIPE
    # --------------------------------------------------------

    stripe_customers, stripe_transactions = (
        transform_stripe(stripe_data)
    )

    # --------------------------------------------------------
    # TRANSFORM SALESFORCE
    # --------------------------------------------------------

    salesforce_customers, salesforce_transactions = (
        transform_salesforce(salesforce_data)
    )

    # --------------------------------------------------------
    # COMBINE BOTH SOURCES
    # --------------------------------------------------------

    all_customers = (
        stripe_customers +
        salesforce_customers
    )

    all_transactions = (
        stripe_transactions +
        salesforce_transactions
    )

    # --------------------------------------------------------
    # VALIDATE DATA
    # --------------------------------------------------------

    valid_customers = validate_customers(
        all_customers
    )

    valid_transactions = validate_transactions(
        all_transactions
    )

    # --------------------------------------------------------
    # CREATE DATAFRAMES
    # --------------------------------------------------------

    customers_df = pd.DataFrame(
        valid_customers
    )

    transactions_df = pd.DataFrame(
        valid_transactions
    )

    # --------------------------------------------------------
    # DISPLAY SUMMARY
    # --------------------------------------------------------

    print("\n==========================================")
    print("       TRANSFORMATION COMPLETED")
    print("==========================================")

    print(
        f"Total customers: "
        f"{len(customers_df)}"
    )

    print(
        f"Total transactions: "
        f"{len(transactions_df)}"
    )

    # --------------------------------------------------------
    # DISPLAY CUSTOMERS
    # --------------------------------------------------------

    print("\n==========================================")
    print("          UNIFIED CUSTOMERS")
    print("==========================================")

    print(
        customers_df.to_string(
            index=False
        )
    )

    # --------------------------------------------------------
    # DISPLAY TRANSACTIONS
    # --------------------------------------------------------

    print("\n==========================================")
    print("        UNIFIED TRANSACTIONS")
    print("==========================================")

    print(
        transactions_df.to_string(
            index=False
        )
    )

    # --------------------------------------------------------
    # SAVE TRANSFORMED DATA
    # --------------------------------------------------------

    customers_output = (
        BASE_DIR /
        "transformed_customers.json"
    )

    transactions_output = (
        BASE_DIR /
        "transformed_transactions.json"
    )

    customers_df.to_json(
        customers_output,
        orient="records",
        indent=2
    )

    transactions_df.to_json(
        transactions_output,
        orient="records",
        indent=2
    )

    print("\n==========================================")
    print("           OUTPUT FILES CREATED")
    print("==========================================")

    print(
        f"Customers: {customers_output}"
    )

    print(
        f"Transactions: {transactions_output}"
    )


# ============================================================
# 9. RUN PROGRAM
# ============================================================

if __name__ == "__main__":
    main()