import calendar
import csv
import io
from datetime import date, timedelta

import pandas as pd
import snowflake.connector
import streamlit as st

# ========== Constants ==========

CSV_COLUMNS = [
    "*InvoiceNo",
    "*Customer",
    "*InvoiceDate",
    "*DueDate",
    "Terms",
    "Item(Product/Service)",
    "ItemDescription",
    "ItemQuantity",
    "ItemRate",
    "*ItemAmount",
    "*ItemTaxCode",
    "ItemTaxAmount",
    "Currency",
    "Service Date",
    "(NOTES)",
]

# Each dict defines one row in the output CSV.
#
# "tenant"             - USERNAME.split('_ETL')[0] from VIEW_TW989YLF_DATASTORECONNECTOR
# "fixed_quantity"     - skip the Snowflake query and use this count instead
# "franchise_filter"   - ILIKE match list against FRANCHISE column (OR logic); None = all sites
# "description_suffix" - appended to "Vantage Point User Subscription ({month})"
# Fields set to None produce an empty cell in the output.
INVOICE_LINE_ITEMS = [
    {
        "tenant": "WALCORP_LLC_",
        "customer": "Walcorp",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "SUB_VALLEY",
        "customer": "PG1 Restaurants",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "PAGE_GRACE_INVESTMENTS",
        "customer": "Page Grace Investments",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "NISAMEX_LLC",
        "customer": "Nisamex LLC",
        "item_rate": 50,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        # Marco Pizza stores are not in Snowflake — quantity hardcoded until a connection exists.
        "tenant": None,
        "fixed_quantity": 54,
        "customer": "MPZ Holdings",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "Marco Pizza's Stores",
    },
    {
        # MPZ_HOLDINGS has DHC (5 stores) and PopUp Bagels (2 stores).
        "tenant": "MPZ_HOLDINGS",
        "customer": "MPZ Hot",
        "item_rate": 75,
        "franchise_filter": ["DHC", "PopUp"],
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "Dave's Hot Chicken & PopUp Stores",
    },
    {
        "tenant": "MOJO_RISING",
        "customer": "Mojo Rising",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "MEDIA_FOOD_MARKETING_INVESTMENTS",
        "customer": "Media Food Marketing Investments",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "MC_BRANDED",
        "customer": "MC Branded LLC",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "KRUWIS",
        "customer": "Kruwis Management, LLC",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "KALO_COMPANIES",
        "customer": "Kalo Companies",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        # JM_VALLEY has both "Jersey Mike's" and "DHC" stores — filter to Jersey Mike's only.
        # Using "Jersey Mike" (no apostrophe) to match both "Jersey Mikes" and "Jersey Mike's".
        "tenant": "JM_VALLEY",
        "customer": "JM Valley Group, Inc",
        "item_rate": 100,
        "franchise_filter": ["Jersey Mike"],
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "Jersey Mike's Stores",
    },
    {
        # JM_VALLEY DHC stores (3 sites: 1197, 1355, 1364).
        "tenant": "JM_VALLEY",
        "customer": "JM Valley Group, Inc",
        "item_rate": 100,
        "franchise_filter": ["DHC"],
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": " - Dave's Hot Chicken",
        "notes": "Dave's Hot Chicken Stores",
    },
    {
        "tenant": "JM_SMITH_HOLDINGS",
        "customer": "JM Smith Holdings",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "JMS_OPCO",
        "customer": "JMS Opco",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "JMB_FOODS",
        "customer": "JMB Foods",
        "item_rate": 75,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "H5H",
        "customer": "High 5 Hospitality",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "GQ_CHICKEN",
        "customer": "Graziano Holdings LLC",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "GAMER_JM_LLC",
        "customer": "Gamer JM LLC",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
    {
        "tenant": "FIVESTARFRAN",
        "customer": "FiveStarFran",
        "item_rate": 100,
        "franchise_filter": None,
        "item_amount": 0,
        "item_tax_code": "0%",
        "currency": "USD",
        "description_suffix": "",
        "notes": "",
    },
]

# ========== Helpers ==========

def month_bounds(d: date) -> tuple[date, date]:
    first = d.replace(day=1)
    last = d.replace(day=calendar.monthrange(d.year, d.month)[1])
    return first, last


def build_csv_row(
    item: dict,
    store_count: int | None,
    invoice_no: str,
    invoice_date: date,
    due_date: date,
    month_name: str,
) -> dict:
    description = f"Vantage Point User Subscription ({month_name}){item['description_suffix']}"

    def _cell(v):
        return None if v is None else v

    return {
        "*InvoiceNo":            invoice_no,
        "*Customer":             item["customer"],
        "*InvoiceDate":          invoice_date.strftime("%d/%m/%Y"),
        "*DueDate":              due_date.strftime("%d/%m/%Y"),
        "Terms":                 "Net 30",
        "Item(Product/Service)": "Vantage Point User Subscriptions",
        "ItemDescription":       description,
        "ItemQuantity":          None if store_count is None else store_count,
        "ItemRate":              _cell(item["item_rate"]),
        "*ItemAmount":           None if store_count is None else item["item_rate"] * store_count,
        "*ItemTaxCode":          _cell(item["item_tax_code"]),
        "ItemTaxAmount":         "",
        "Currency":              _cell(item["currency"]),
        "Service Date":          "",
        "(NOTES)":               item["notes"],
    }


# ========== Snowflake ==========

@st.cache_resource
def get_conn():
    cfg = st.secrets["snowflake"]
    kwargs = {
        "account":  cfg["account"],
        "user":     cfg["user"],
        "password": cfg["password"],
    }
    if "warehouse" in cfg:
        kwargs["warehouse"] = cfg["warehouse"]
    if "role" in cfg:
        kwargs["role"] = cfg["role"]
    return snowflake.connector.connect(**kwargs)



def build_tenant_lookup(conn, internal_db: str) -> dict[str, str]:
    """Returns {tenant_name: snowflake_db_name} from the internal DSC view."""
    sql = f"""
        SELECT username, database
        FROM "{internal_db}"."ETL"."VIEW_TW989YLF_DATASTORECONNECTOR"
        WHERE name ILIKE '%primary%'
          AND id != '7c4f81b5-e65a-4307-8387-34f19f622e7e'
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        rows = cur.fetchall()

    return {username.split("_ETL")[0]: db_name for username, db_name in rows}


def count_active_stores(
    account: str,
    username: str,
    password: str,
    db_name: str,
    first_day: date,
    last_day: date,
    franchise_filter: list[str] | None,
) -> int | None:
    franchise_clause = ""
    if franchise_filter:
        conditions = " OR ".join(f"FRANCHISE ILIKE '%%{f}%%'" for f in franchise_filter)
        franchise_clause = f"AND ({conditions})"

    sql = f"""
        SELECT COUNT(DISTINCT SITE_ID)
        FROM DAILY_SALES
        WHERE DATE_OF_BUSINESS >= %s
          AND DATE_OF_BUSINESS <= %s
          {franchise_clause}
    """
    try:
        conn = snowflake.connector.connect(
            account=account,
            user=username,
            password=password,
            database=db_name,
            schema="REPORTING",
        )
        with conn, conn.cursor() as cur:
            cur.execute(sql, (str(first_day), str(last_day)))
            result = cur.fetchone()
            return int(result[0]) if result and result[0] is not None else 0
    except Exception as exc:
        st.warning(f"Store count failed for `{db_name}` (filter={franchise_filter}): {exc}")
        return None


# ========== UI ==========

st.set_page_config(page_title="QSR Invoice Generator", layout="wide")
st.title("QSR Invoice Generator")

today = date.today()

sel_col_m, sel_col_y = st.columns([3, 1])
selected_month = sel_col_m.selectbox(
    "Billing month",
    range(1, 13),
    index=today.month - 1,
    format_func=lambda m: date(2000, m, 1).strftime("%B"),
)
selected_year = int(sel_col_y.number_input("Year", min_value=2020, max_value=2035, value=today.year, step=1))

# Billing period = selected month
first_day = date(selected_year, selected_month, 1)
last_day = date(selected_year, selected_month, calendar.monthrange(selected_year, selected_month)[1])
month_name = first_day.strftime("%B")

# Invoice date = last day of the month before the billing month
if selected_month == 1:
    inv_month, inv_year = 12, selected_year - 1
else:
    inv_month, inv_year = selected_month - 1, selected_year
inv_date = date(inv_year, inv_month, calendar.monthrange(inv_year, inv_month)[1])
due_date = inv_date + timedelta(days=30)
invoice_prefix = inv_date.strftime("%Y%m")

col1, col2, col3 = st.columns(3)
col1.metric("Billing Period", f"{first_day}  to  {last_day}")
col2.metric("Invoice Date", inv_date.strftime("%d/%m/%Y"))
col3.metric("Due Date", due_date.strftime("%d/%m/%Y"))

st.divider()

if st.button("Generate Invoices", type="primary"):
    try:
        conn = get_conn()
        internal_db = st.secrets["snowflake"]["internal_database"]
        account = st.secrets["snowflake"]["account"]
    except Exception as exc:
        st.error(f"Snowflake connection failed: {exc}")
        st.info(
            "Make sure `.streamlit/secrets.toml` is configured. "
            "See `secrets.toml.example` for the required fields."
        )
        st.stop()

    with st.status("Generating invoices...", expanded=True) as status:
        try:
            tenant_lookup = build_tenant_lookup(conn, internal_db)
            st.write(f"Loaded {len(tenant_lookup)} tenants from DSC view.")
            with st.expander("DSC tenant keys (for debugging)"):
                st.write(sorted(tenant_lookup.keys()))
        except Exception as exc:
            st.error(f"Failed to load tenant lookup: {exc}")
            st.stop()

        rows = []
        for seq, item in enumerate(INVOICE_LINE_ITEMS, start=1):
            invoice_no = f"{invoice_prefix}{seq:03d}"
            label = item["customer"]
            if item.get("franchise_filter"):
                label += f" ({', '.join(item['franchise_filter'])})"

            if "fixed_quantity" in item:
                qty = item["fixed_quantity"]
                st.write(f"{label}: {qty} stores (fixed)")
            else:
                tenant = item["tenant"]
                if tenant not in tenant_lookup:
                    st.warning(f"Tenant '{tenant}' not found in DSC view — skipping '{item['customer']}'")
                    continue
                if tenant not in st.secrets.get("tenants", {}):
                    st.warning(f"No credentials configured for tenant '{tenant}' — skipping '{item['customer']}'")
                    continue
                db_name = tenant_lookup[tenant]
                creds = st.secrets["tenants"][tenant]
                qty = count_active_stores(account, creds["username"], creds["password"], db_name, first_day, last_day, item["franchise_filter"])
                st.write(f"{label}: {qty} stores")

            rows.append(build_csv_row(item, qty, invoice_no, inv_date, due_date, month_name))

        status.update(label=f"Complete - {len(rows)} invoice rows generated.", state="complete")

    st.subheader("Preview")
    st.dataframe(pd.DataFrame(rows), use_container_width=True)

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)

    st.download_button(
        label="Download CSV",
        data=buf.getvalue().encode("utf-8"),
        file_name=f"invoice_import_qsr_{last_day.strftime('%Y%m%d')}.csv",
        mime="text/csv",
        type="primary",
    )
