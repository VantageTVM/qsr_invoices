# QSR Invoice Generator

A Streamlit app that queries Snowflake for active store counts per tenant and produces a CSV ready for import into accounting software (QuickBooks-style format).

## What it does

1. You select a billing month and year.
2. The app connects to Snowflake, looks up each tenant's database via the internal DSC view, and counts distinct active stores in `DAILY_SALES` for the selected period.
3. Some line items use a hardcoded fixed quantity (e.g. Marco Pizza stores not yet in Snowflake).
4. Some tenants have multiple line items filtered by franchise (e.g. JM Valley split across Jersey Mike's and Dave's Hot Chicken).
5. Invoice date is set to the last day of the month preceding the billing month; due date is Net 30.
6. Results are shown as a preview table and downloadable as a CSV named `invoice_import_qsr_YYYYMMDD.csv`.

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure Snowflake credentials

Copy the example secrets file and fill in your values:

```bash
cp .streamlit/secrets.toml.example .streamlit/secrets.toml
```

The `[snowflake]` block authenticates to the internal database. Each tenant also needs its own credentials block so the app can query that tenant's Snowflake database directly:

```toml
[snowflake]
account           = "xy12345.us-east-1"
user              = "your-username"
password          = "your-password"
warehouse         = "your-warehouse"   # optional
role              = "your-role"        # optional
internal_database = "VANTAGE_INTERNAL"

[tenants.WALCORP_LLC_]
username = "..."
password = "..."

[tenants.SUB_VALLEY]
username = "..."
password = "..."
# ... one block per tenant key in INVOICE_LINE_ITEMS
```

Tenant keys match the `tenant` field in `INVOICE_LINE_ITEMS` inside `app.py`.

### 3. Run

```bash
streamlit run app.py
```

## Adding or updating a customer

Edit the `INVOICE_LINE_ITEMS` list in [app.py](app.py). Each entry supports:

| Field | Description |
|---|---|
| `tenant` | Tenant key from the DSC view (matches `USERNAME.split('_ETL')[0]`). Set to `None` for fixed-quantity rows. |
| `fixed_quantity` | Skip Snowflake and use this count directly (omit the field to query Snowflake). |
| `customer` | Customer name as it appears in the accounting import. |
| `item_rate` | Per-store monthly rate (USD). |
| `franchise_filter` | List of ILIKE patterns to filter the `FRANCHISE` column. `None` includes all sites. |
| `item_tax_code` | Tax code string (e.g. `"0%"`). |
| `currency` | Currency code (e.g. `"USD"`). |
| `description_suffix` | Appended to `"Vantage Point User Subscription (Month)"`. |
| `notes` | Populates the `(NOTES)` column in the CSV. |
