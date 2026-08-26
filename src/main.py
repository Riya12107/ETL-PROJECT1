from fastapi import FastAPI, HTTPException

from src.extraction.stripe_api import StripeAPI

app = FastAPI(
    title="Stripe Raw Data API",
    description="Fetch raw data from Stripe, store it as JSON, and display it.",
    version="1.0.0",
)


@app.get("/")
def home():
    return {
        "message": "Stripe Raw Data API is running",
        "docs": "/docs",
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/stripe/customers")
def get_customers(limit: int = 10):
    if limit < 1 or limit > 100:
        raise HTTPException(
            status_code=400,
            detail="limit must be between 1 and 100",
        )

    try:
        stripe = StripeAPI()
        return stripe.fetch_and_store_customers(limit=limit)

    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    except Exception as exc:
        print("ERROR:", repr(exc))
        raise HTTPException(
        status_code=500,
        detail=str(exc),
    )
