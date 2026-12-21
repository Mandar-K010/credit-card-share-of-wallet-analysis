# Co-Branded Credit Card Share of Wallet Analysis

**Synchrony Analytics Hackathon | Individual project**

This project investigates a decline in the share of merchant spending captured by a co-branded credit card. The central business question is whether customers are reducing their spending at the merchant or continuing to shop while shifting to other payment methods.

> **Portfolio status:** In progress. The original hackathon analysis is being documented and independently validated before the final case study is published. Reported results will be labelled as original submission results until they have been reproduced and checked.

## Business question

Why are customers continuing to spend at the merchant but increasingly choosing payment methods other than the co-branded credit card?

## Project objectives

1. Understand the customer and transaction datasets.
2. Measure Share of Wallet (SoW) during each customer's active card window, following the case's stated rules.
3. Compare customer spending and payment-method behaviour across the two fiscal years.
4. Identify customer segments and potential card-lapse risk.
5. Evaluate whether behavioural features can help prioritize retention activity.
6. Translate the analysis into practical business recommendations.

## Data overview

The source package contains four CSV files:

| File | Records | Purpose |
|---|---:|---|
| Customer Data.csv | 45,000 | Customer profile and card-account attributes |
| Transaction Data.csv | 446,425 | Merchant sales and returns across payment methods |
| Category Code.csv | 10 | Category-code lookup |
| Payment Code.csv | 5 | Payment-method lookup |

The observed transaction period is 1 August 2024 to 31 July 2026. The fiscal year runs August through July: FY2025 is 1 August 2024–31 July 2025; FY2026 is 1 August 2025–31 July 2026.

**Data handling:** The raw CSVs are intentionally not included in this repository. They contain customer-level demographic and credit-account fields linked by a persistent identifier. Keep the originals locally in data/raw/. Only publish row-level data if the data owner has explicitly authorized redistribution and the data has been reviewed for privacy risk. A .gitignore rule alone does not protect files uploaded through GitHub's browser interface.

See docs/data_dictionary.md for columns, table relationships, data checks and interpretation rules.

## Repository structure

- data/raw/: original CSVs kept locally; not committed
- data/processed/: derived data; review before publishing
- docs/: data dictionary and documentation
- notebooks/: reproducible analysis scripts
- outputs/figures/ and outputs/tables/: reviewed outputs
- src/: reusable project code

## Getting started

Copy the four original CSVs into data/raw/ using these exact filenames:

- Customer Data.csv
- Transaction Data.csv
- Category Code.csv
- Payment Code.csv

Install dependencies with: python -m pip install -r requirements.txt

Run the data audit from the repository root with: python notebooks/01_data_understanding.py

The script prints dataset dimensions, key and foreign-key checks, missing-value counts, transaction-type counts, card-account profile counts and checks for the repeated Number_of_Transactions field. It writes a text report and a compact CSV summary to outputs/.

## Analysis roadmap

- [x] Initial source-file inventory and data dictionary
- [x] Initial data-relationship and quality audit
- [ ] Reproducible data cleaning and preprocessing
- [ ] Exploratory data analysis
- [ ] Share of Wallet and fixed-cohort reconstruction
- [ ] Customer segmentation validation
- [ ] Lapse-target definition and predictive-model validation
- [ ] Business recommendations and limitations
- [ ] Final case study, visualizations and portfolio presentation

## Important analytical rules

- Preserve the original transaction amount. Create a separate signed amount for net-spend calculations: Sale = positive; Return = negative.
- Do not sum Number_of_Transactions. It is a customer-level count repeated on Sale rows and missing on Return rows.
- Do not automatically remove transactions after card closure from total merchant-spend analysis. Such transactions may represent spending through other payment methods.
- Apply the customer's active card window when calculating SoW, according to the original case methodology.
- Use the August–July fiscal-year definition.
- Distinguish original hackathon results from any corrected or independently revalidated results.

## Tools

Python, pandas, NumPy, Matplotlib and scikit-learn. Precise methods and model results will be documented only after the corresponding implementation and outputs are validated.

## Author contribution

This was a solo hackathon project. The project owner confirms personal responsibility for the end-to-end work, including data preparation, exploratory analysis, Share of Wallet calculations, customer segmentation, predictive modelling, evaluation, recommendations, Python implementation and presentation.
