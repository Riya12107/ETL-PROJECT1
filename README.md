# Stripe FastAPI Raw Data Fetcher

Simple Phase-1 ETL component:

Stripe API -> FastAPI -> Fetch raw data -> Store JSON -> Display JSON

## Project structure

```text
stripe-fastapi-raw/
├── src/
│   ├── extraction/
│   │   └── stripe_api.py
│   ├── utils/
│   │   ├── config.py
│   │   └── logger.py
│   └── main.py
├── data/
│   └── raw/
│       └── stripe/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Setup

### 1. Create virtual environment

Windows PowerShell:

```powershell
python -m venv venv
.env\Scripts\Activate.ps1
```

If PowerShell activation is blocked:

```powershell
.env\Scripts\python.exe -m pip install -r requirements.txt
```

### 2. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 3. Create `.env`

```powershell
Copy-Item .env.example .env
```

Put your Stripe test secret key in `.env`:

```env
STRIPE_SECRET_KEY=sk_test_xxxxxxxxxxxxx
STRIPE_API_BASE=https://api.stripe.com/v1
```

Never commit `.env` to GitHub.

### 4. Run FastAPI

```powershell
python -m uvicorn src.main:app --reload
```

### 5. Open Swagger

```text
http://127.0.0.1:8000/docs
```

Use:

```text
GET /stripe/customers
```

Set `limit` between 1 and 100.

## Raw data output

The complete raw Stripe response is saved as:

```text
data/
└── raw/
    └── stripe/
        └── customers/
            └── YYYY-MM-DD/
                └── customers_YYYYMMDD_HHMMSS.json
```

The same raw response is returned by the FastAPI endpoint.

## Current scope

This version intentionally contains only:

- FastAPI
- Stripe API connection
- Customer data extraction
- Raw JSON storage
- Raw JSON display
- Basic error handling
- Environment-variable configuration
- Logging

Pagination, transformation, validation, database loading, S3, Airflow, alerts and Docker can be added as the next phases.
