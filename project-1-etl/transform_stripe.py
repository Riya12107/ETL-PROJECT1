import json
import pandas as pd


# 1. Read the raw JSON file
with open("Sample Data/Stripe_raw.json", "r") as file:
    raw_data = json.load(file)


# 2. Convert raw JSON data into a DataFrame
df = pd.DataFrame(raw_data)


# 3. Clean email addresses
df["email"] = df["email"].str.strip().str.lower()


# 4. Handle missing company values
df["company"] = df["company"].fillna("Unknown")


# 5. Rename fields to the unified schema
df = df.rename(columns={
    "id": "source_id",
    "created": "source_created_at"
})


# 6. Add the source system
df["source"] = "stripe"


# 7. Select the final unified fields
df = df[
    [
        "source",
        "source_id",
        "name",
        "email",
        "company",
        "source_created_at"
    ]
]


# 8. Display the transformed data
print(df)
