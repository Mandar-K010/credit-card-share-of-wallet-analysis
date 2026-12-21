# Model validation note

## What the original submission reported

The hackathon report and pipeline reported:

- Logistic Regression test AUC-ROC: **0.605**
- Highest predicted-risk decile lift: **1.31×**
- Base lapse rate: **36.1%**

The report defined a lapse as a customer who used the ABC co-branded card in FY2025 and recorded no ABC card activity in FY2026.

## Why the figures are not labelled validated

In the submitted `build_model()` implementation, the target is created as:

```python
now_abc = set(ct[(ct.Fiscal_Year == current)
                 & (ct.Payment_Code == ABC_PAYMENT_CODE)].Customer_ID)
f["lapsed"] = (~f.index.isin(now_abc)).astype(int)
```

This labels every customer in the fixed cohort without current-year ABC activity as lapsed. It does not first require prior-year ABC card activity, even though the written definition does.

A corrected target should define the eligible population explicitly:

```python
prior_abc = set(ct[(ct.Fiscal_Year == prior)
                   & (ct.Payment_Code == ABC_PAYMENT_CODE)].Customer_ID)
current_abc = set(ct[(ct.Fiscal_Year == current)
                     & (ct.Payment_Code == ABC_PAYMENT_CODE)].Customer_ID)

eligible = sorted(prior_abc)
lapsed = {customer: int(customer not in current_abc)
          for customer in eligible}
```

After this change, the training population, lapse rate, train/test split, AUC and decile lift must all be recalculated. The corrected figures should replace the reported ones only after the full model has been rerun and checked.

## How to present this responsibly

- It is accurate to say that an exploratory Logistic Regression model was included in the original hackathon submission.
- It is accurate to report the AUC and lift as *original submission metrics*, with this caveat.
- Do not describe the model as production-ready or claim validated individual prediction.
- The descriptive Share of Wallet and payment-substitution findings are the primary portfolio story; the model validation issue is separate from those findings.
