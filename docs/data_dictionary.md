# Data Dictionary — Co-Branded Credit Card Share of Wallet Project

## 1. Source files

| Source file | Rows | Columns | Role |
|---|---:|---:|---|
| `Customer Data.csv` | 45,000 | 8 | One row per customer profile |
| `Transaction Data.csv` | 446,425 | 8 | One row per merchant sale or return |
| `Category Code.csv` | 10 | 2 | Category-code lookup |
| `Payment Code.csv` | 5 | 2 | Payment-method lookup |

Transaction observation period: **1 August 2024 to 31 July 2026**.

## 2. Data model and relationships

```text
Customer Data (1) -------- (many) Transaction Data
  Customer_ID (key)             Customer_ID (reference)

Category Code (1) -------- (many) Transaction Data
  Category_Code (key)            Category_Code (reference)

Payment Code (1) ---------- (many) Transaction Data
  Payment_Code (key)             Payment_Code (reference)
```

`Transaction_ID` is unique in the transaction table. The initial audit found no unmatched customer, category or payment references in the supplied files.

## 3. Customer Data.csv

| Column | Meaning | Notes |
|---|---|---|
| `Customer_ID` | Customer identifier | 45,000 unique values. A pseudonymous identifier does not by itself make row-level records safe to publish. |
| `Age` | Age in years | Customer demographic attribute. |
| `Gender` | Gender category in the profile | Customer demographic attribute. |
| `Membership_Type` | Membership tier | `Prime` or `Non-Prime`. |
| `Credit_Card_Open_Date` | Card account opening date | Missing together with other card-account attributes for 6,836 profiles. |
| `Credit_Card_Closed_Date` | Card account closure date | Missing for accounts with no recorded close date. |
| `Credit_Card_Limit` | Recorded credit limit | Missing for the same 6,836 profiles without card-account fields. |
| `Credit_Card_APR` | Recorded annual percentage rate | Missing for the same 6,836 profiles without card-account fields. |

### Card-account profile counts

- 45,000 customer profiles in total.
- 38,164 profiles have a recorded card open date, credit limit and APR.
- 30,500 of those have no recorded close date.
- 7,664 have a recorded close date.
- 6,836 have all four card-account fields (`Open_Date`, `Closed_Date`, `Limit`, `APR`) missing.

Treat these as source-data states. Do not automatically impute missing account dates or financial terms.

## 4. Transaction Data.csv

| Column | Meaning | Notes |
|---|---|---|
| `Customer_ID` | Customer associated with a transaction | Every transaction customer ID matched a row in Customer Data in the initial audit. |
| `Transaction_ID` | Transaction identifier | 446,425 unique values in the supplied data. |
| `Transaction_Date` | Transaction date | Source strings use `DD-MM-YYYY`; parse with `format="%d-%m-%Y"`. |
| `Category_Code` | Merchant category code | Maps to Category Code.csv. |
| `Transaction_Type` | Transaction event | `Sale` or `Return`; initial counts were 401,976 Sale and 44,449 Return rows. |
| `Transaction_Amount` | Recorded transaction amount | Raw values are positive for both Sale and Return rows. Preserve this source field. |
| `Payment_Code` | Payment instrument code | Maps to Payment Code.csv; code 3 represents the co-branded ABC Bank card. |
| `Number_of_Transactions` | Customer-level Sale-row count repeated on Sale rows | Null on Return rows. It is not a row-level count and must not be summed. |

### `Number_of_Transactions` interpretation

In the supplied data, the value is constant across each customer's Sale rows and equals that customer's Sale-row count in the full observed period. Recalculate period-specific counts from transaction rows when required; do not reuse this full-period field for fiscal-year-specific counts.

## 5. Category Code.csv

| Category_Code | Category |
|---:|---|
| 1 | Grocery |
| 2 | Electronics |
| 3 | Apparel |
| 4 | Beauty |
| 5 | Furniture |
| 6 | Kids And Toys |
| 7 | Large Applicances |
| 8 | Outdoor |
| 9 | Travel |
| 10 | Bill Payments |

The source label `Large Applicances` appears misspelled. Preserve the raw source value; a presentation layer may display `Large Appliances` with the correction documented.

## 6. Payment Code.csv

| Payment_Code | Payment_Method |
|---:|---|
| 1 | Debit Card |
| 2 | Other Bank Credit Card |
| 3 | ABC Bank Credit Card |
| 4 | Cash/UPI |
| 5 | XYZ Wallet |

## 7. Important interpretation rules

1. The transaction table captures merchant activity through multiple payment instruments, not only the co-branded card. Transactions outside an account's open/close window are not automatically invalid merchant transactions.
2. The submitted Share of Wallet methodology restricts its numerator and denominator to transactions inside the customer's card-active window, inclusive of open and close dates.
3. Initial validation found all 79,514 transactions on payment code 3 inside the corresponding recorded card-active window.
4. The fiscal year runs August through July: FY2025 = 1 Aug 2024–31 Jul 2025; FY2026 = 1 Aug 2025–31 Jul 2026.
5. For net-spend analysis, create a derived signed field: Sale = positive amount; Return = negative amount. Preserve the raw amount.
6. Do not treat `Number_of_Transactions` as a per-row count. Use transaction rows or a correctly scoped aggregation.
7. For any lapse model, define the eligible population and target explicitly. A customer should not be called lapsed solely because they have no current-year card activity if they were never active in the prior-year reference period.

## 8. Public portfolio data handling

The source files contain customer-level demographics and credit attributes (age, gender, membership, credit limit, APR and account dates) associated with persistent customer identifiers. This starter repository intentionally excludes the raw CSVs. Keep them locally in `data/raw/`. Before public redistribution of row-level records, confirm explicit data-owner approval for redistribution and assess privacy/re-identification risk. Prefer aggregate outputs or a synthetic sample for a public portfolio.
