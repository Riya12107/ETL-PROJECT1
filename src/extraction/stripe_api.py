import json
from datetime import datetime
from pathlib import Path

import requests

from src.utils.config import settings
from src.utils.logger import logger


class StripeAPI:

    def __init__(self):
        if not settings.stripe_secret_key:
            raise ValueError(
                "STRIPE_SECRET_KEY is missing in the .env file"
            )

        self.base_url = settings.stripe_api_base

        self.headers = {
            "Authorization": f"Bearer {settings.stripe_secret_key}",
            "Content-Type": "application/x-www-form-urlencoded",
        }

    def fetch_customers(self, limit: int = 10):
        url = f"{self.base_url}/customers"

        params = {
            "limit": limit,
        }

        logger.info("Fetching customers from Stripe...")

        response = requests.get(
            url,
            headers=self.headers,
            params=params,
            timeout=30,
        )

        if response.status_code != 200:
            raise Exception(
                f"Stripe API Error: "
                f"{response.status_code} - {response.text}"
            )

        data = response.json()

        logger.info(
            "Fetched %s customers",
            len(data.get("data", [])),
        )

        return data

    def save_raw_data(self, data, resource="customers"):
        today = datetime.now().strftime("%Y-%m-%d")

        output_directory = (
            Path("data")
            / "raw"
            / "stripe"
            / resource
            / today
        )

        output_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        file_path = (
            output_directory
            / f"{resource}_{timestamp}.json"
        )

        with file_path.open(
            "w",
            encoding="utf-8",
        ) as file:
            json.dump(
                data,
                file,
                indent=4,
                ensure_ascii=False,
            )

        logger.info("Raw data saved: %s", file_path)

        return str(file_path)

    def fetch_and_store_customers(self, limit: int = 10):
        data = self.fetch_customers(limit=limit)

        file_path = self.save_raw_data(
            data,
            resource="customers",
        )

        return {
            "status": "success",
            "resource": "customers",
            "records": len(data.get("data", [])),
            "file": file_path,
            "data": data,
        }
