"""Step 2: profile the Synchrony source files and validate their relationships.

Expected local layout (the raw CSVs are intentionally excluded from the repo):
    data/raw/Customer Data.csv
    data/raw/Transaction Data.csv
    data/raw/Category Code.csv
    data/raw/Payment Code.csv

Run from the project root:
    python notebooks/01_data_understanding.py

Outputs:
    outputs/data_quality_report.txt
    outputs/tables/data_quality_summary.csv
"""
from __future__ import annotations

from pathlib import Path
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data" / "raw"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
TABLE_DIR = OUTPUT_DIR / "tables"

FILES = {
    "customers": "Customer Data.csv",
    "transactions": "Transaction Data.csv",
    "categories": "Category Code.csv",
    "payments": "Payment Code.csv",
}


def load_csv(path: Path, date_columns: list[str] | None = None) -> pd.DataFrame:
    """Load a required CSV and parse its known date columns safely."""
    if not path.exists():
        raise FileNotFoundError(
            f"Missing input: {path}\n"
            f"Copy the four original CSV files into: {DATA_DIR}"
        )

    df = pd.read_csv(path)
    for column in date_columns or []:
        if column in df.columns:
            date_format = "%d-%m-%Y" if column == "Transaction_Date" else "%Y-%m-%d"
            df[column] = pd.to_datetime(
                df[column], format=date_format, errors="coerce"
            )
    return df


def main() -> int:
    try:
        customers = load_csv(
            DATA_DIR / FILES["customers"],
            ["Credit_Card_Open_Date", "Credit_Card_Closed_Date"],
        )
        transactions = load_csv(
            DATA_DIR / FILES["transactions"], ["Transaction_Date"]
        )
        categories = load_csv(DATA_DIR / FILES["categories"])
        payments = load_csv(DATA_DIR / FILES["payments"])
    except (FileNotFoundError, pd.errors.ParserError, ValueError) as exc:
        print(f"INPUT ERROR: {exc}", file=sys.stderr)
        return 1

    lines: list[str] = []
    summary: list[dict[str, object]] = []

    def log(message: str = "") -> None:
        print(message)
        lines.append(message)

    log("SYNCHRONY SHARE OF WALLET — DATA UNDERSTANDING REPORT")
    log("=" * 62)
    log("\n1. SOURCE TABLE SIZES")

    tables = [
        ("Customer Data", customers),
        ("Transaction Data", transactions),
        ("Category Code", categories),
        ("Payment Code", payments),
    ]
    for name, frame in tables:
        log(f"{name:20s}: {len(frame):>9,} rows | {len(frame.columns)} columns")
        summary.append(
            {"check": f"{name} rows", "value": len(frame), "status": "INFO"}
        )

    log("\n2. TRANSACTION PERIOD")
    date_min = transactions["Transaction_Date"].min()
    date_max = transactions["Transaction_Date"].max()
    min_label = date_min.date() if pd.notna(date_min) else "UNAVAILABLE"
    max_label = date_max.date() if pd.notna(date_max) else "UNAVAILABLE"
    log(f"{min_label} to {max_label}")
    log(
        "Unparsed transaction dates: "
        f"{int(transactions['Transaction_Date'].isna().sum()):,}"
    )

    log("\n3. PRIMARY-KEY CHECKS")
    key_checks = [
        ("Customer_ID duplicates", customers, "Customer_ID"),
        ("Transaction_ID duplicates", transactions, "Transaction_ID"),
        ("Category_Code duplicates", categories, "Category_Code"),
        ("Payment_Code duplicates", payments, "Payment_Code"),
    ]
    for label, frame, column in key_checks:
        count = int(frame[column].duplicated().sum())
        status = "PASS" if count == 0 else "REVIEW"
        log(f"{label}: {count:,} [{status}]")
        summary.append({"check": label, "value": count, "status": status})

    log("\n4. FOREIGN-KEY CHECKS")
    fk_checks = [
        ("Transaction customer IDs without profile", "Customer_ID", customers, "Customer_ID"),
        ("Transaction category codes without lookup", "Category_Code", categories, "Category_Code"),
        ("Transaction payment codes without lookup", "Payment_Code", payments, "Payment_Code"),
    ]
    for label, transaction_col, lookup, lookup_col in fk_checks:
        missing = len(
            set(transactions[transaction_col].dropna())
            - set(lookup[lookup_col].dropna())
        )
        status = "PASS" if missing == 0 else "REVIEW"
        log(f"{label}: {missing:,} [{status}]")
        summary.append({"check": label, "value": missing, "status": status})

    log("\n5. MISSING VALUES — CUSTOMER DATA")
    for column, count in customers.isna().sum().items():
        log(f"{column}: {int(count):,}")
        summary.append(
            {"check": f"Customer missing: {column}", "value": int(count), "status": "INFO"}
        )

    log("\n6. MISSING VALUES — TRANSACTION DATA")
    for column, count in transactions.isna().sum().items():
        log(f"{column}: {int(count):,}")
        summary.append(
            {"check": f"Transaction missing: {column}", "value": int(count), "status": "INFO"}
        )

    log("\n7. TRANSACTION TYPE COUNTS")
    for transaction_type, count in transactions["Transaction_Type"].value_counts(
        dropna=False
    ).items():
        log(f"{transaction_type}: {int(count):,}")
        summary.append(
            {
                "check": f"Transaction type: {transaction_type}",
                "value": int(count),
                "status": "INFO",
            }
        )

    log("\n8. CARD-ACCOUNT PROFILE")
    open_date = customers["Credit_Card_Open_Date"]
    close_date = customers["Credit_Card_Closed_Date"]
    profile_counts = {
        "Profiles with card open date": int(open_date.notna().sum()),
        "Profiles without card open date": int(open_date.isna().sum()),
        "Recorded open accounts (no close date)": int(
            (open_date.notna() & close_date.isna()).sum()
        ),
        "Recorded closed accounts": int(close_date.notna().sum()),
    }
    for label, count in profile_counts.items():
        log(f"{label}: {count:,}")
        summary.append({"check": label, "value": count, "status": "INFO"})

    log("\n9. NUMBER_OF_TRANSACTIONS VALIDATION")
    sales = transactions.loc[transactions["Transaction_Type"].eq("Sale")]
    per_customer = sales.groupby("Customer_ID")["Number_of_Transactions"]
    actual_sale_rows = sales.groupby("Customer_ID").size()
    recorded_count = per_customer.first()
    constant_count = bool(per_customer.nunique().le(1).all())
    matches_actual = bool(recorded_count.eq(actual_sale_rows).all())
    return_nulls = int(
        transactions.loc[
            transactions["Transaction_Type"].eq("Return"),
            "Number_of_Transactions",
        ].isna().sum()
    )
    log(f"Constant within each customer's Sale rows: {constant_count}")
    log(f"Equals full-period Sale-row count per customer: {matches_actual}")
    log(f"Nulls on Return rows: {return_nulls:,}")
    summary.extend(
        [
            {
                "check": "Number_of_Transactions constant within customer",
                "value": constant_count,
                "status": "PASS" if constant_count else "REVIEW",
            },
            {
                "check": "Number_of_Transactions equals Sale-row count",
                "value": matches_actual,
                "status": "PASS" if matches_actual else "REVIEW",
            },
            {
                "check": "Number_of_Transactions nulls on returns",
                "value": return_nulls,
                "status": "INFO",
            },
        ]
    )

    log("\n10. PAYMENT-METHOD COUNTS")
    payment_labels = payments.set_index("Payment_Code")["Payment_Method"]
    for code, count in transactions["Payment_Code"].value_counts().sort_index().items():
        label = payment_labels.get(code, "UNMAPPED")
        log(f"{code}: {label} — {int(count):,} rows")

    log("\n11. CATEGORY COUNTS")
    category_labels = categories.set_index("Category_Code")["Category"]
    for code, count in transactions["Category_Code"].value_counts().sort_index().items():
        label = category_labels.get(code, "UNMAPPED")
        log(f"{code}: {category_labels.get(code, 'UNMAPPED')} — {int(count):,} rows")

    log("\nINTERPRETATION REMINDERS")
    log("- Keep original Transaction_Amount; derive signed net amount separately.")
    log("- Do not sum Number_of_Transactions; it is repeated at customer level.")
    log("- Do not remove all post-closure merchant transactions from total merchant spend.")
    log("- Apply active-card windows specifically when calculating Share of Wallet.")
    log("- Keep source customer-level CSV files out of a public repository.")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    TABLE_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "data_quality_report.txt").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    pd.DataFrame(summary).to_csv(
        TABLE_DIR / "data_quality_summary.csv", index=False
    )
    print(f"\nSaved report: {OUTPUT_DIR / 'data_quality_report.txt'}")
    print(f"Saved summary: {TABLE_DIR / 'data_quality_summary.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
