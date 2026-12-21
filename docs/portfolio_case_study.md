# Portfolio Case Study: Co-Branded Credit Card Share of Wallet

## Executive summary

This solo analytics project investigated a decline in Share of Wallet (SoW) on a co-branded credit card at a retail merchant. The key diagnostic question was whether customers were spending less at the merchant or continuing to shop while shifting payment to other instruments.

The original submission's fixed-cohort analysis found that SoW declined from **43.0% in FY2025 to 24.4% in FY2026** among the same **18,070** cardholders whose accounts stayed open throughout the observation period. Their total merchant spend fell only **2.7%**, from **₹22.58 crore to ₹21.98 crore**. This supports a payment-substitution interpretation: the merchant retained most of the spend, but the co-branded card captured a smaller share.

## Business context and objective

The hackathon case described a co-branded credit card whose share of merchant spending was declining. The objectives were to:

- diagnose the decline in card usage;
- identify meaningful cardholder segments;
- rank lower-SoW / lapse-risk customers for prioritised action; and
- recommend practical ways to increase card usage at the merchant.

The merchant and issuer are referred to as XYZ and ABC in the case materials.

## Data

The supplied data contained:

- 446,425 transaction records;
- 45,000 customer profiles;
- 10 merchant categories;
- 5 payment methods; and
- a 24-month observation period from 1 August 2024 to 31 July 2026.

The transaction data included Sale and Return rows. The analysis used an August–July fiscal calendar and calculated SoW within each customer's recorded card-active window.

Raw customer-level files are not published in this repository. They contain profile and credit-account attributes linked to persistent customer identifiers.

## Analytical approach

### Data preparation

Transaction, customer, category and payment-method tables were linked. Returns were sign-adjusted for net-spend calculations while preserving the original transaction amount. The customer-level `Number_of_Transactions` field was treated as a repeated customer attribute rather than a per-row measure.

### Share of Wallet and fixed cohort

SoW was calculated as the co-branded card's net spend divided by total merchant net spend within the relevant active-card window. A fixed cohort of 18,070 customers whose accounts remained open throughout the full observation period was compared across FY2025 and FY2026 to reduce changes in customer composition as an explanation.

### Diagnostics

The analysis compared:

- card spend, average ticket size, transactions per active user and active users;
- category-level card share against reward rates;
- net spend by payment instrument;
- daily and monthly card activity around the fiscal-year boundary; and
- card return rates against all payment methods.

### Customer segmentation

The FY2026 analysis population of 31,407 cardholders was divided into five rule-based segments using SoW and net card spend: dormant, low SoW, mid SoW, high SoW, and returns-only / no-net-spend.

## Key results from the original submission

| Finding | Original submission result |
|---|---:|
| Fixed cohort size | 18,070 |
| Fixed-cohort SoW, FY2025 | 43.0% |
| Fixed-cohort SoW, FY2026 | 24.4% |
| Fixed-cohort merchant spend change | −2.7% |
| ABC card net-spend change | −32.7% |
| Debit card net-spend change | +16.7% |
| Other-bank credit-card net-spend change | +12.6% |
| FY2026 portfolio SoW | 24.5% |
| Estimated non-card merchant spend in FY2026 cardholder analysis population | ₹26.59 crore |

The payment-method results distinguish competitor substitution from merchant-owned wallet usage. Debit and other-bank credit cards are competitor instruments; the merchant wallet reflects reallocation within the merchant ecosystem.

## Segment implications

| Segment | Customers | Estimated non-card spend |
|---|---:|---:|
| Dormant (net card spend ≤ 0) | 12,704 | ₹10.99 crore |
| Low SoW | 5,856 | ₹8.90 crore |
| Mid SoW | 6,397 | ₹6.37 crore |
| High SoW | 4,604 | ₹0.75 crore |
| Returns only / no net spend | 1,846 | Negative net amount |

The low- and mid-SoW segments together contained 12,253 customers and approximately ₹15.27 crore in estimated non-card spend. These figures indicate where to investigate and prioritise; they should not be interpreted as guaranteed recoverable revenue.

## Recommendations

1. **Investigate the discontinuity first.** Review reward-programme changes, checkout placement/default instrument, and payment authentication or authorisation changes around 1 August 2025.
2. **Improve the payment prompt.** Test making the co-branded card and its applicable reward more visible at checkout.
3. **Reactivate dormant users through feedback.** Reach customers who still shop at the merchant on another instrument and ask what prevents card use.
4. **Target low- and mid-SoW users.** Test personalised foregone-reward messaging and threshold-based spend-share incentives.
5. **Avoid subsidising high-SoW users unnecessarily.** Allocate incremental incentive budget where the potential upside is larger.
6. **Measure incrementality.** Use customer-level randomised holdouts stratified by segment and evaluate incremental SoW rather than raw post-campaign share.

## Limitations and interpretation

This is an observational analysis. The discontinuity around 1 August 2025 is a strong diagnostic clue, but the dataset does not include the time-varying operational records needed to identify the specific cause. Stable returns are only a proxy for service quality. The estimated non-card spend is not necessarily recoverable.

The original submission reported a Logistic Regression AUC of 0.605 and top-decile lift of 1.31×. The submitted script's lapse target needs reconciliation: its implementation marks anyone without FY2026 card activity as lapsed, without first restricting to customers who used the card in FY2025. Those model figures are retained as reported submission outputs, not presented as validated predictive performance. See [model validation note](model_validation_note.md).

## My contribution

This was a solo hackathon project. I personally completed the data preparation, exploratory analysis, Share of Wallet and cohort calculations, payment-method diagnostics, customer segmentation, exploratory modelling and model evaluation, recommendations, Python implementation and final presentation.
