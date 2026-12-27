# Co-Branded Credit Card Share of Wallet Analysis

**Synchrony Analytics Hackathon 2026 · Solo project · Python**

> **The central finding:** In a fixed cohort of 18,070 cardholders, Share of Wallet on the co-branded card fell from **43.0% to 24.4%**, while the same customers' total merchant spend declined by only **2.7%**. The evidence points to payment-instrument substitution rather than a comparable fall in merchant demand.

This project examines declining Share of Wallet (SoW) on a co-branded credit card. It combines transaction-level analysis, fixed-cohort diagnostics, payment-method comparisons, customer segmentation and a proposed retention strategy.

**Portfolio note:** The descriptive findings below are reported from the original hackathon submission. The model result is separately caveated because its implemented target needs reconciliation with the stated lapse definition. See [model validation note](docs/model_validation_note.md).

## At a glance

| Dataset | Volume / scope |
|---|---:|
| Transaction records | 446,425 |
| Customer profiles | 45,000 |
| Observation period | 1 Aug 2024 – 31 Jul 2026 |
| Payment methods | 5 |
| Fixed cohort | 18,070 customers |

## The business question

Were customers spending less at the merchant, or were they continuing to shop while choosing other payment instruments instead of the co-branded card?

The analysis measures Share of Wallet within each cardholder's active-account window, compares the same continuously open-card cohort across two fiscal years, and examines where merchant spend moved.

## Key findings from the original submission

### 1. Fixed-cohort Share of Wallet fell sharply

![Fixed-cohort Share of Wallet](outputs/figures/fixed_cohort_sow.svg)

- FY2025 SoW: **43.0%**
- FY2026 SoW: **24.4%**
- Change: **−18.6 percentage points**
- The same cohort's merchant spend moved from **₹22.58 crore to ₹21.98 crore (−2.7%)**.

### 2. The payment mix shifted

![Payment instrument spend changes](outputs/figures/payment_instrument_shift.svg)

From FY2025 to FY2026, net spend on the ABC co-branded card declined **32.7% (−₹4.18 crore)**. Debit card spend increased 16.7%, other-bank credit card spend increased 12.6%, Cash/UPI increased 5.7%, and the merchant-owned wallet increased 4.7%.

The wallet should be interpreted separately from competitor instruments: it is an internal merchant-ecosystem shift, not a rival-issuer gain.

### 3. The change was abrupt around the fiscal-year boundary

![Daily card activity around the boundary](outputs/figures/daily_break_boundary.svg)

The submitted analysis recorded 133 ABC card transactions on 31 July 2025 and 86 on 1 August 2025. This is an observed discontinuity, not proof of what caused it. The source data does not contain operational change logs that identify the trigger.

### 4. Segmentation made the opportunity actionable

![Customer segment sizes and estimated non-card spend](outputs/figures/customer_segments.svg)

The FY2026 analysis population contained 31,407 cardholders. The rule-based segmentation identified dormant, low-, mid- and high-SoW customers, plus returns-only / no-net-spend cases.

The 12,253 low- and mid-SoW customers represented **₹15.27 crore** in estimated non-card merchant spend in the original report. This is a prioritisation pool, not guaranteed recoverable revenue.

## Methodology

1. Joined transaction records to category and payment-method lookup tables.
2. Preserved raw transaction amounts and created signed net amounts so returns reduce net spend.
3. Derived August–July fiscal years.
4. Calculated SoW inside the card open/close window.
5. Compared a fixed cohort whose cards remained open throughout the observation period.
6. Diagnosed the change using spend decomposition, category/reward comparisons, payment-method substitution and return-rate checks.
7. Segmented cardholders using SoW thresholds and prepared a logistic-regression lapse-ranking analysis in the original submission.

## Business recommendations

- Investigate issuer and merchant change records around 1 August 2025 before launching incentives.
- Test checkout prompts and make the relevant card reward visible at the payment decision.
- Use feedback-led win-back outreach for dormant cardholders.
- Test personalised foregone-reward messaging and threshold-based incentives for low- and mid-SoW customers.
- Avoid unnecessary incentive spend on already high-SoW customers.
- Evaluate interventions with a stratified randomised holdout and incremental SoW, not just absolute post-campaign results.

## Important limitations and model note

- The analysis is observational. It identifies the shape and timing of the decline but cannot establish the causal trigger.
- The available return-rate metric is only a proxy for service quality.
- Estimated non-card spend is not the same as recoverable revenue.
- The original submission reported a Logistic Regression test AUC of **0.605** and a highest-decile lift of **1.31×**. However, the implemented target in the submitted script labels all fixed-cohort customers without FY2026 card activity as lapsed; it does not first require FY2025 card activity. The model metrics are therefore documented as original-submission outputs, not independently validated performance. Details: [model validation note](docs/model_validation_note.md).

## Repository guide

- [Portfolio case study](docs/portfolio_case_study.md)
- [Data dictionary](docs/data_dictionary.md)
- [Model validation note](docs/model_validation_note.md)
- [Original hackathon pipeline — unmodified source](sow_pipeline.py)
- [Data understanding / audit script](notebooks/01_data_understanding.py)
- [LinkedIn post draft](docs/linkedin_post.md)

Raw customer-level CSVs are intentionally not included. They contain demographic and card-account attributes tied to persistent customer identifiers. Keep source data local in `data/raw/`; use approved aggregate outputs or synthetic data for public demonstrations. The original `sow_pipeline.py` is preserved as submitted, including its original `DATA_DIR = "./"` and `OUT_DIR = "./output"` settings. To run it locally, place the four source CSVs in the working directory or change `DATA_DIR` in your local copy to `./data/raw/`. Do not commit the raw files. Generated outputs are written to `./output/`.

## Original source code

The root-level `sow_pipeline.py` is the unmodified expanded pipeline from the `86062500001-Submission` folder in the original hackathon ZIP. It is retained as the original source of record. The earlier repository-adapted duplicate has been removed. The original pipeline's lapse-target definition is documented in [model validation note](docs/model_validation_note.md).

## Tools

Python · pandas · NumPy · Matplotlib · scikit-learn · Logistic Regression · Customer Segmentation · Share of Wallet Analysis

## Individual contribution

This was a solo hackathon project. I handled the end-to-end work: data preparation, exploratory analysis, SoW calculations, fixed-cohort analysis, payment-method diagnostics, customer segmentation, exploratory modelling, evaluation, business recommendations, Python pipeline and presentation.
