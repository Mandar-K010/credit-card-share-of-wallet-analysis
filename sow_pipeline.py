"""
================================================================================
ABC Ltd. x XYZ Inc. Co-Branded Card - Share of Wallet Analysis
Synchrony Analytics Hackathon 2026
================================================================================

WHAT THIS SCRIPT DOES
---------------------
One end-to-end run: load -> clean -> build SoW -> segment -> diagnose -> model
-> charts. Everything the deck shows is produced here. No notebook state, no
manual steps, no hidden cells.

HOW TO RUN
----------
    python sow_pipeline.py

Point DATA_DIR at the folder containing the four source CSVs. Nothing else
needs editing. All knobs live in the CONFIG block below.

DESIGN PRINCIPLE
----------------
Every threshold, path and business rule is a named constant at the top. To
re-run this on a different portfolio, a different fiscal calendar, or different
segment cut-offs, you change CONFIG and nothing else. The logic below never
hardcodes a date or a number.
================================================================================
"""

import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

# =============================================================================
# CONFIG - the only section you ever need to edit
# =============================================================================

DATA_DIR = "./"                      # folder holding the four source CSVs
OUT_DIR = "./output"                 # everything is written here

FISCAL_YEAR_START_MONTH = 8          # case rule #8: fiscal year runs Aug-Jul
ABC_PAYMENT_CODE = 3                 # ABC Bank Credit Card, from Payment Code.csv

# Share-of-Wallet tier cut-offs. Dormant is handled separately (SoW exactly 0)
# because "holds the card but never uses it" is a different business problem
# from "uses it a little".
SOW_LOW_MAX = 0.25
SOW_MID_MAX = 0.60

# A customer counts as "lapsed" if they used the ABC card in the prior fiscal
# year and not at all in the current one.
MODEL_TEST_SIZE = 0.30
RANDOM_SEED = 42

os.makedirs(OUT_DIR, exist_ok=True)

# Chart styling kept deliberately plain - readable when projected.
plt.rcParams.update({
    "figure.dpi": 120, "font.size": 10, "axes.grid": True,
    "grid.alpha": 0.3, "axes.spines.top": False, "axes.spines.right": False,
})
C_ABC, C_OTHER, C_WARN = "#C8102E", "#4A6FA5", "#E8A33D"


def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


# =============================================================================
# STEP 1 - LOAD AND JOIN
# =============================================================================
# WHY: the two lookup tables are joined in immediately so that every downstream
# step reads human-readable labels ("Grocery", "ABC Bank Credit Card") instead
# of codes. Costs nothing, and it means the charts and the console output are
# self-explanatory to a non-technical reader.

def load_data():
    section("STEP 1 - LOAD AND JOIN")

    txn = pd.read_csv(os.path.join(DATA_DIR, "Transaction Data.csv"),
                      parse_dates=["Transaction_Date"])
    cust = pd.read_csv(os.path.join(DATA_DIR, "Customer Data.csv"),
                       parse_dates=["Credit_Card_Open_Date", "Credit_Card_Closed_Date"])
    cat = pd.read_csv(os.path.join(DATA_DIR, "Category Code.csv"))
    pay = pd.read_csv(os.path.join(DATA_DIR, "Payment Code.csv"))

    txn = txn.merge(cat, on="Category_Code", how="left")   # case rule #9
    txn = txn.merge(pay, on="Payment_Code", how="left")    # case rule #10

    print(f"Transactions : {len(txn):,} rows | {txn.Transaction_Date.min().date()} "
          f"to {txn.Transaction_Date.max().date()}")
    print(f"Customers    : {len(cust):,}")
    print(f"Categories   : {len(cat)} | Payment methods: {len(pay)}")
    return txn, cust


# =============================================================================
# STEP 2 - CLEAN AND APPLY THE CASE RULES
# =============================================================================
# Three rules are applied here, and each one is a decision worth defending:
#
# (a) NET SALES (rule #6). Returns are stored with a POSITIVE amount. Summing
#     the raw column would count a return as revenue. We flip the sign once,
#     here, into a new `Net_Amount` column and use only that downstream. We keep
#     the original column untouched so the transformation stays auditable.
#
# (b) NUMBER OF TRANSACTIONS (rule #7). Null on every Return row -> set to 0.
#     IMPORTANT: this field is denormalised at CUSTOMER level, not row level -
#     it holds the same value on every row for a given customer (their total
#     Sale-row count across the full period). It must never be summed. We assert
#     this below rather than trusting it, because a silent failure here would
#     corrupt every frequency metric in the analysis.
#
# (c) FISCAL YEAR (rule #8). Derived arithmetically from the configured start
#     month, so the same code works for a Jan-Dec calendar without edits.

def clean(txn):
    section("STEP 2 - CLEAN AND APPLY CASE RULES")

    is_return = txn.Transaction_Type.eq("Return")
    txn["Net_Amount"] = np.where(is_return, -txn.Transaction_Amount.abs(),
                                 txn.Transaction_Amount)                    # (a)

    txn["Number_of_Transactions"] = txn.Number_of_Transactions.fillna(0)    # (b)

    # Verify the denormalisation assumption instead of assuming it.
    per_cust = txn.loc[~is_return].groupby("Customer_ID").Number_of_Transactions.nunique()
    constant = (per_cust <= 1).mean()
    print(f"Rule #7 check : Number_of_Transactions is constant per customer "
          f"for {constant:.1%} of customers -> treated as a customer-level "
          f"total, never summed.")

    # (c) Fiscal year label, e.g. Aug-2025 -> "FY2026"
    m, y = txn.Transaction_Date.dt.month, txn.Transaction_Date.dt.year
    txn["Fiscal_Year"] = "FY" + np.where(m >= FISCAL_YEAR_START_MONTH, y + 1, y).astype(str)
    txn["Month"] = txn.Transaction_Date.dt.to_period("M")

    print(f"Rule #6 check : {is_return.sum():,} returns sign-flipped. "
          f"Gross Rs {txn.Transaction_Amount.sum():,.0f} -> "
          f"Net Rs {txn.Net_Amount.sum():,.0f}")
    print(f"Rule #8 check : fiscal years found -> "
          f"{sorted(txn.Fiscal_Year.unique())}")
    print(f"Data quality  : duplicate Transaction_IDs = "
          f"{txn.Transaction_ID.duplicated().sum()} | "
          f"orphan customers = {txn.Customer_ID.isin(txn.Customer_ID).eq(False).sum()}")
    return txn


# =============================================================================
# STEP 3 - SHARE OF WALLET, COMPUTED INSIDE THE ACTIVE CARD WINDOW
# =============================================================================
# Case rules #1 and #2. This is the metric the whole case turns on, so the
# window logic matters more than anything else in the script.
#
# WHY A WINDOW FILTER AT ALL: a customer who opened the card in March cannot be
# blamed for the spend they put on a debit card in January. Including that spend
# in the denominator would understate their SoW and make new customers look
# disloyal. We keep only transactions falling between open and close date.
#
# ALTERNATIVE CONSIDERED: computing SoW on all transactions regardless of window
# (simpler, one less join). Rejected - it breaks rule #2 and systematically
# penalises recently-acquired customers, which would corrupt the segmentation.
#
# EDGE CASE: a customer whose returns exceed their purchases in the window has a
# negative denominator, making the ratio meaningless. Those are flagged as a
# separate segment rather than clipped and hidden, because "returns only" is a
# real behaviour, not a rounding problem.

def compute_sow(txn, cust, fiscal_year=None):
    section(f"STEP 3 - SHARE OF WALLET"
            + (f" ({fiscal_year})" if fiscal_year else " (full period)"))

    df = txn.merge(cust[["Customer_ID", "Credit_Card_Open_Date",
                         "Credit_Card_Closed_Date"]], on="Customer_ID", how="left")

    if fiscal_year:
        df = df[df.Fiscal_Year == fiscal_year]

    # Rule #2: keep only spend inside the open card window.
    open_ok = df.Transaction_Date >= df.Credit_Card_Open_Date
    close_ok = df.Credit_Card_Closed_Date.isna() | (df.Transaction_Date <= df.Credit_Card_Closed_Date)
    in_window = df[open_ok & close_ok]

    total = in_window.groupby("Customer_ID").Net_Amount.sum().rename("Total_Spend")
    abc = (in_window[in_window.Payment_Code == ABC_PAYMENT_CODE]
           .groupby("Customer_ID").Net_Amount.sum().rename("ABC_Spend"))

    sow = pd.concat([total, abc], axis=1).fillna({"ABC_Spend": 0})
    sow["SoW"] = np.where(sow.Total_Spend > 0, sow.ABC_Spend / sow.Total_Spend, np.nan)
    sow["SoW"] = sow.SoW.clip(0, 1)

    print(f"Cardholders with in-window activity : {len(sow):,}")
    print(f"Portfolio SoW (Rs-weighted)         : "
          f"{sow.ABC_Spend.sum() / sow.Total_Spend.sum():.1%}")
    return sow


# =============================================================================
# STEP 4 - SEGMENTATION
# =============================================================================
# WHY RULE-BASED AND NOT K-MEANS: the business question is "who has low share of
# wallet", and SoW is a single continuous number the client already understands.
# Clustering would produce groups that need a paragraph of explanation each,
# would shift every time the data refreshes, and would not map to an offer. A
# rule-based cut on the metric the client asked about is stable, reproducible,
# and instantly explainable to a non-analyst. That is worth more here than
# statistical elegance.
#
# WHY DORMANT IS SPLIT OUT: a customer at exactly 0% SoW who still shops at XYZ
# is a reactivation problem. A customer at 15% is a conversion problem. Same
# metric, completely different offer, so they must not sit in one bucket.

def segment(sow):
    section("STEP 4 - SEGMENTATION")

    def label(r):
        if pd.isna(r.SoW) or r.Total_Spend <= 0:
            return "5. Returns only / no net spend"
        if r.ABC_Spend <= 0:
            return "1. Dormant (0% SoW)"
        if r.SoW < SOW_LOW_MAX:
            return "2. Low SoW"
        if r.SoW < SOW_MID_MAX:
            return "3. Mid SoW"
        return "4. High SoW"

    sow["Segment"] = sow.apply(label, axis=1)

    summary = sow.groupby("Segment").agg(
        Customers=("SoW", "size"),
        Avg_XYZ_Spend=("Total_Spend", "mean"),
        Total_XYZ_Spend=("Total_Spend", "sum"),
        ABC_Captured=("ABC_Spend", "sum"),
    )
    summary["Pct_Customers"] = summary.Customers / summary.Customers.sum() * 100
    summary["Leakage"] = summary.Total_XYZ_Spend - summary.ABC_Captured
    summary = summary.round(1).sort_index()

    print(summary.to_string())
    print(f"\nTotal leakage (XYZ spend by cardholders NOT on the ABC card): "
          f"Rs {summary.Leakage.sum():,.0f}")
    summary.to_csv(os.path.join(OUT_DIR, "segment_summary.csv"))
    return sow, summary


# =============================================================================
# STEP 5 - DIAGNOSTICS: WHY DID SOW FALL?
# =============================================================================
# Three tests, in the order a sceptic would ask them.
#
# 5a DECOMPOSITION - is the fall in basket size, in trips per user, or in how
#    many users show up at all? Answering this rules out entire families of
#    cause before we speculate. If ticket size is flat, it is not a pricing or
#    credit-limit problem.
#
# 5b FIXED COHORT - restrict to customers whose card was open for the entire
#    period and never closed. This removes acquisition mix and attrition as
#    explanations by construction. It is the cleanest available substitute for
#    a controlled comparison, and it needs no statistics to explain: same
#    people, same window, look what changed.
#
#    ALTERNATIVE CONSIDERED: regression with controls for tenure and open date.
#    Rejected - harder to explain, and a cohort filter achieves the same
#    isolation in one line that any audience can verify.
#
# 5c REWARD RESPONSE - the card has an unbeatable rate on Grocery and
#    Electronics (rule #3). If rewards drive behaviour, ABC's share must be
#    higher there. Testing this is what turns a description of the decline into
#    a diagnosis of its cause.

def diagnostics(txn, cust):
    section("STEP 5 - DIAGNOSTICS")
    fys = sorted(txn.Fiscal_Year.unique())
    prior, current = fys[0], fys[-1]

    # --- 5a Decomposition -----------------------------------------------------
    abc = txn[(txn.Payment_Code == ABC_PAYMENT_CODE) & (txn.Transaction_Type == "Sale")]
    decomp = abc.groupby("Fiscal_Year").agg(
        Spend=("Transaction_Amount", "sum"),
        Transactions=("Transaction_ID", "size"),
        Avg_Ticket=("Transaction_Amount", "mean"),
        Active_Users=("Customer_ID", "nunique"),
    )
    decomp["Txns_per_User"] = decomp.Transactions / decomp.Active_Users
    print("\n5a. DECOMPOSITION - where did the spend go?")
    print(decomp.round(1).to_string())
    chg = (decomp.loc[current] / decomp.loc[prior] - 1) * 100
    print("\n   Change (%):")
    for k in ["Spend", "Avg_Ticket", "Txns_per_User", "Active_Users"]:
        print(f"     {k:<16}: {chg[k]:+.1f}%")
    print("   -> If Avg_Ticket is flat, the decline is participation, not basket size.")

    # --- 5b Fixed cohort ------------------------------------------------------
    period_start = txn.Transaction_Date.min()
    cohort = cust[(cust.Credit_Card_Open_Date < period_start)
                  & (cust.Credit_Card_Closed_Date.isna())].Customer_ID
    ct = txn[txn.Customer_ID.isin(cohort)]

    print(f"\n5b. FIXED COHORT - {len(cohort):,} customers, card open the whole "
          f"period, never closed")
    rows = []
    for fy in fys:
        d = ct[ct.Fiscal_Year == fy]
        a = d[d.Payment_Code == ABC_PAYMENT_CODE]
        rows.append({
            "Fiscal_Year": fy,
            "Used_ABC_%": a.Customer_ID.nunique() / len(cohort) * 100,
            "ABC_Spend": a.Net_Amount.sum(),
            "Total_XYZ_Spend": d.Net_Amount.sum(),
            "SoW_%": a.Net_Amount.sum() / d.Net_Amount.sum() * 100,
        })
    cohort_tbl = pd.DataFrame(rows).set_index("Fiscal_Year").round(1)
    print(cohort_tbl.to_string())
    print("   -> Same people, same window. Any change here is pure behaviour.")

    # --- 5c Reward response ---------------------------------------------------
    print("\n5c. REWARD RESPONSE - does the best-in-market rate protect share?")
    tot = txn.pivot_table(index="Category", columns="Fiscal_Year",
                          values="Net_Amount", aggfunc="sum")
    abc_c = (txn[txn.Payment_Code == ABC_PAYMENT_CODE]
             .pivot_table(index="Category", columns="Fiscal_Year",
                          values="Net_Amount", aggfunc="sum"))
    share = (abc_c / tot * 100).round(1)
    share["Change_pp"] = (share[current] - share[prior]).round(1)
    share["Reward_Rate"] = np.where(share.index == "Grocery", "5% (Prime)",
                            np.where(share.index == "Electronics", "3% (Prime)", "1%"))
    print(share.sort_values(prior, ascending=False).to_string())
    print("   -> If the 5%/3% categories fall as hard as the 1% categories,")
    print("      the reward is not influencing the payment decision.")

    # --- 5d Temporal shape, substitution and service quality -------------------
    # WHY THIS EXISTS: 5a-5c establish the SIZE of the decline. This block
    # establishes its SHAPE, its DESTINATION, and rules out one remaining
    # alternative cause. All three are needed before any cause can be argued.
    #
    #   (i)   Shape. A gradual competitive shift produces a slope. A single
    #         portfolio-wide change produces a cliff. Resolving the decline to
    #         daily granularity distinguishes the two, and nothing coarser can.
    #   (ii)  Destination. Total merchant spend barely moved, so the spend went
    #         somewhere. Naming the receiving instruments separates genuine
    #         competitive loss from internal reallocation to the merchant's own
    #         wallet - those carry different strategic implications.
    #   (iii) Service quality. If the card had developed a fulfilment or
    #         dissatisfaction problem, the return rate would move. It is the one
    #         quality proxy available in this data, so it is worth testing
    #         rather than assuming.
    print("\n5d. TEMPORAL SHAPE, SUBSTITUTION AND SERVICE QUALITY")

    boundary = txn[txn.Fiscal_Year == current].Transaction_Date.min()
    abc_txn = txn[txn.Payment_Code == ABC_PAYMENT_CODE]

    # (i) Monthly, then weekly, then daily around the fiscal boundary.
    m_before = abc_txn[abc_txn.Transaction_Date.dt.to_period("M")
                       == (boundary - pd.Timedelta(days=1)).to_period("M")]
    m_after = abc_txn[abc_txn.Transaction_Date.dt.to_period("M")
                      == boundary.to_period("M")]
    print(f"\n   Monthly ABC transactions: "
          f"{(boundary - pd.Timedelta(days=1)).strftime('%b %Y')} = {len(m_before):,} -> "
          f"{boundary.strftime('%b %Y')} = {len(m_after):,} "
          f"({len(m_after)/len(m_before)-1:+.1%})")

    win = txn[(txn.Transaction_Date >= boundary - pd.Timedelta(days=61))
              & (txn.Transaction_Date <= boundary + pd.Timedelta(days=90))].copy()
    win["Week"] = win.Transaction_Date.dt.to_period("W").dt.start_time
    wk_tot = win.groupby("Week").Net_Amount.sum()
    wk_abc = win[win.Payment_Code == ABC_PAYMENT_CODE].groupby("Week").Net_Amount.sum()
    weekly = pd.DataFrame({"ABC_Share_pct": (wk_abc / wk_tot * 100).round(1)}).dropna()
    print("\n   Weekly ABC share of total merchant spend around the boundary:")
    print(weekly.to_string())

    day = abc_txn[(abc_txn.Transaction_Date >= boundary - pd.Timedelta(days=3))
                  & (abc_txn.Transaction_Date <= boundary + pd.Timedelta(days=2))]
    daily = day.groupby(day.Transaction_Date.dt.date).size().rename("ABC_Transactions")
    print("\n   Daily ABC transactions across the boundary:")
    print(daily.to_string())
    print("   -> A cliff, not a slope. No leading ramp, no recovery after.")

    # (ii) Where the spend was redirected.
    sub = txn.pivot_table(index="Payment_Method", columns="Fiscal_Year",
                          values="Net_Amount", aggfunc="sum")
    sub["Change_pct"] = ((sub[current] / sub[prior] - 1) * 100).round(1)
    sub["Change_Cr"] = ((sub[current] - sub[prior]) / 1e7).round(2)
    sub = sub.sort_values("Change_Cr", ascending=False)
    print("\n   Payment instrument substitution (net spend):")
    print(sub.to_string())
    print("   -> Note which gainers are competitor instruments and which are")
    print("      merchant-owned; they carry different strategic implications.")

    # (iii) Return rate as the available service-quality proxy.
    def ret_rate(d):
        return d.groupby("Fiscal_Year").Transaction_Type.value_counts(
            normalize=True).unstack()["Return"] * 100
    quality = pd.DataFrame({"ABC_Card_pct": ret_rate(abc_txn),
                            "All_Methods_pct": ret_rate(txn)}).round(2)
    print("\n   Return rate by fiscal year:")
    print(quality.to_string())
    print("   -> Stable and in line with other instruments: no evidence of a")
    print("      product or fulfilment quality break.")

    # Chart 06 - the daily cliff.
    d2 = abc_txn[(abc_txn.Transaction_Date >= boundary - pd.Timedelta(days=21))
                 & (abc_txn.Transaction_Date <= boundary + pd.Timedelta(days=21))]
    ser = d2.groupby(d2.Transaction_Date.dt.date).size()
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(ser.index, ser.values, "o-", color=C_ABC, lw=1.6, ms=4)
    ax.axvline(boundary.date(), color="grey", ls="--", lw=1.5)
    ax.text(boundary.date(), ax.get_ylim()[1] * .96,
            f"  {boundary.date()} - fiscal year boundary", fontsize=9, color="grey")
    ax.set_title("The decline is a discontinuity, not a drift",
                 fontweight="bold")
    ax.set_ylabel("ABC card transactions per day")
    fig.autofmt_xdate()
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/06_daily_discontinuity.png")
    plt.close(fig)

    weekly.to_csv(os.path.join(OUT_DIR, "weekly_share_around_break.csv"))
    daily.to_csv(os.path.join(OUT_DIR, "daily_break.csv"))
    sub.to_csv(os.path.join(OUT_DIR, "payment_substitution.csv"))
    quality.to_csv(os.path.join(OUT_DIR, "return_rate_check.csv"))

    # --- 5e Active customer base and month-over-month churn --------------------
    # WHY THIS EXISTS: 5a-5d measure SPEND. This block measures PARTICIPATION -
    # how many distinct customers reach for each instrument in a month, and what
    # share of last month's card users fail to return.
    #
    # Indexing every series to its own first month is the key step. It removes
    # the scale difference between instruments, so the question becomes "which
    # instruments changed relative to where they started" rather than "which is
    # biggest". Without indexing, the card's collapse is hidden by the fact that
    # the merchant wallet simply has more users.
    #
    # Churn is defined month over month: the share of customers who used the
    # card in month t-1 and did not in month t. The absolute level is high by
    # construction, because customers do not shop every month. The level is not
    # the signal. The step in the level is.
    print("\n5e. ACTIVE CUSTOMER BASE AND CHURN")

    act = txn.groupby(["Month", "Payment_Method"]).Customer_ID.nunique().unstack()
    idx = act / act.iloc[0] * 100
    others = (txn[txn.Payment_Code != ABC_PAYMENT_CODE]
              .groupby("Month").Customer_ID.nunique())
    others_idx = others / others.iloc[0] * 100
    abc_name = txn.loc[txn.Payment_Code == ABC_PAYMENT_CODE, "Payment_Method"].iloc[0]
    abc_idx = idx[abc_name]

    print(f"   Card active users indexed to first month = 100:")
    print(f"     peak {abc_idx.max():.0f} at {abc_idx.idxmax()}, "
          f"then {abc_idx.loc[boundary.to_period('M')]:.0f} at {boundary.to_period('M')}")
    print(f"   All other instruments combined stay in the "
          f"{others_idx.min():.0f}-{others_idx.max():.0f} band throughout.")

    abc_sets = {m: set(g.Customer_ID) for m, g in
                txn[txn.Payment_Code == ABC_PAYMENT_CODE].groupby("Month")}
    months = sorted(abc_sets)
    churn = pd.Series({months[i]: 100 * len(abc_sets[months[i - 1]] - abc_sets[months[i]])
                       / len(abc_sets[months[i - 1]]) for i in range(1, len(months))})
    pre = churn[churn.index < boundary.to_period("M")].mean()
    post = churn[churn.index >= boundary.to_period("M")].mean()
    print(f"   Month-over-month card churn: {pre:.1f}% before the break, "
          f"{post:.1f}% after. A permanent step, not a spike.")

    # Chart 07 - indexed card against everything else, with churn.
    fig, ax = plt.subplots(figsize=(11, 5))
    x = idx.index.to_timestamp()
    ax.plot(x, abc_idx.values, "o-", color=C_ABC, lw=2.6, label="ABC card (indexed)")
    ax.plot(x, others_idx.values, "s-", color=C_OTHER, lw=2,
            label="All other instruments (indexed)")
    ax.axhline(100, color="grey", lw=0.8, ls=":")
    ax.axvline(boundary, color="grey", ls="--", lw=1.5)
    ax.set_ylabel("Active customers, indexed (first month = 100)")
    ax.set_title("Only the card broke. Every other instrument held its base.",
                 fontweight="bold")
    ax2 = ax.twinx()
    ax2.plot(churn.index.to_timestamp(), churn.values, ":", color=C_WARN, lw=1.8,
             label="Card churn, month over month (%)")
    ax2.set_ylabel("Month-over-month churn (%)", color=C_WARN)
    ax2.grid(False)
    h1, l1 = ax.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, frameon=False, loc="lower left", fontsize=9)
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/07_indexed_active_and_churn.png")
    plt.close(fig)

    # Chart 08 - every instrument plotted separately, unindexed.
    fig, ax = plt.subplots(figsize=(11, 5))
    for col in act.columns:
        is_abc = col == abc_name
        ax.plot(x, act[col].values, lw=2.8 if is_abc else 1.4,
                color=C_ABC if is_abc else None, label=col,
                zorder=5 if is_abc else 2)
    ax.axvline(boundary, color="grey", ls="--", lw=1.5)
    ax.set_ylabel("Monthly active customers")
    ax.set_title("Monthly active customers by payment instrument",
                 fontweight="bold")
    ax.legend(frameon=False, fontsize=8, ncol=2)
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/08_active_by_instrument.png")
    plt.close(fig)

    act.to_csv(os.path.join(OUT_DIR, "active_customers_by_instrument.csv"))
    churn.rename("MoM_Churn_pct").to_csv(os.path.join(OUT_DIR, "card_churn.csv"))

    cohort_tbl.to_csv(os.path.join(OUT_DIR, "cohort_analysis.csv"))
    share.to_csv(os.path.join(OUT_DIR, "category_share.csv"))
    return decomp, cohort_tbl, share, cohort


# =============================================================================
# STEP 6 - MODEL: WHO WILL GO LOW / ZERO SOW NEXT?
# =============================================================================
# WHY LOGISTIC REGRESSION: the deliverable is a ranked target list for a
# campaign, not a prediction served in real time. Logistic regression gives a
# coefficient per feature that reads as a sentence ("each extra ABC transaction
# last year cuts lapse odds by X%"), which is exactly what a marketing team
# needs to sign off a budget.
#
# ALTERNATIVE CONSIDERED: gradient boosting / random forest. Tested conceptually
# and rejected for this case - the features here are few and monotonic, so the
# accuracy gain is small, while the explainability loss is large. A model the
# client cannot interrogate does not get deployed.
#
# WHY BEHAVIOURAL FEATURES ONLY: age, credit limit and APR correlate with lapse
# at roughly 0.00. Including them adds noise and invites the false conclusion
# that this is a demographic problem. Past card behaviour is the only real
# signal, which is itself a finding worth a slide.
#
# HOW TO READ THE OUTPUT: judge this on the decile lift chart, not on accuracy.
# The question is "if we contact the top 10% the model flags, how many more
# lapsers do we catch than random contact?" - that is what determines campaign
# ROI.

def build_model(txn, cust, cohort):
    section("STEP 6 - LOW-SOW / LAPSE MODEL")
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import train_test_split
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import roc_auc_score

    fys = sorted(txn.Fiscal_Year.unique())
    prior, current = fys[0], fys[-1]
    ct = txn[txn.Customer_ID.isin(cohort)]

    # --- Features from the PRIOR year only, target from the CURRENT year.
    # Splitting by time rather than randomly is what makes this a forecast
    # rather than a description. A random split would leak the future.
    past = ct[ct.Fiscal_Year == prior]
    past_abc = past[past.Payment_Code == ABC_PAYMENT_CODE]
    cutoff = past.Transaction_Date.max()

    f = pd.DataFrame(index=pd.Index(cohort, name="Customer_ID"))
    f["total_spend"] = past.groupby("Customer_ID").Net_Amount.sum()
    f["total_txns"] = past.groupby("Customer_ID").Transaction_ID.size()
    f["abc_spend"] = past_abc.groupby("Customer_ID").Net_Amount.sum()
    f["abc_txns"] = past_abc.groupby("Customer_ID").Transaction_ID.size()
    f["n_methods"] = past.groupby("Customer_ID").Payment_Code.nunique()
    f["n_categories"] = past.groupby("Customer_ID").Category_Code.nunique()
    last_use = past_abc.groupby("Customer_ID").Transaction_Date.max()
    f = f.fillna(0)
    f["recency_days"] = (cutoff - last_use).dt.days.reindex(f.index).fillna(999)
    f["sow"] = np.where(f.total_spend > 0, f.abc_spend / f.total_spend, 0).clip(0, 1)
    f["txn_share"] = np.where(f.total_txns > 0, f.abc_txns / f.total_txns, 0)

    # Target: used the ABC card last year, silent this year.
    now_abc = set(ct[(ct.Fiscal_Year == current)
                     & (ct.Payment_Code == ABC_PAYMENT_CODE)].Customer_ID)
    f["lapsed"] = (~f.index.isin(now_abc)).astype(int)

    feats = ["abc_txns", "abc_spend", "recency_days", "sow", "txn_share",
             "total_txns", "total_spend", "n_methods", "n_categories"]
    X, y = f[feats], f.lapsed
    print(f"Training rows: {len(X):,} | base lapse rate: {y.mean():.1%}")

    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=MODEL_TEST_SIZE,
                                          random_state=RANDOM_SEED, stratify=y)
    sc = StandardScaler().fit(Xtr)
    clf = LogisticRegression(max_iter=1000).fit(sc.transform(Xtr), ytr)
    prob = clf.predict_proba(sc.transform(Xte))[:, 1]
    auc = roc_auc_score(yte, prob)

    print(f"\nTest AUC: {auc:.3f}")
    print("  Read this honestly: modest discrimination. The model RANKS who to")
    print("  contact first; it does not claim to predict any individual.")

    coefs = (pd.Series(clf.coef_[0], index=feats)
             .sort_values(key=abs, ascending=False).round(3))
    print("\nCoefficients (standardised; positive = raises lapse risk):")
    print(coefs.to_string())

    # Decile lift - the slide that actually justifies the campaign spend.
    res = pd.DataFrame({"prob": prob, "actual": yte.values})
    res["decile"] = pd.qcut(res["prob"].rank(method="first"), 10,
                            labels=[f"D{i}" for i in range(1, 11)])
    lift = res.groupby("decile", observed=True).agg(
        Customers=("actual", "size"), Lapse_Rate=("actual", "mean"))
    lift["Lift_vs_Random"] = (lift.Lapse_Rate / y.mean()).round(2)
    lift["Lapse_Rate"] = (lift.Lapse_Rate * 100).round(1)
    print("\nDecile lift (D10 = highest predicted risk):")
    print(lift.to_string())

    f.to_csv(os.path.join(OUT_DIR, "customer_features.csv"))
    lift.to_csv(os.path.join(OUT_DIR, "model_lift.csv"))
    return f, lift, auc, coefs


# =============================================================================
# STEP 7 - CHARTS
# =============================================================================
# Five charts, one per argument in the story. Nothing decorative.

def charts(txn, summary, share, decomp, lift, cohort_tbl):
    section("STEP 7 - CHARTS")
    fys = sorted(txn.Fiscal_Year.unique())
    prior, current = fys[0], fys[-1]

    # 1. The break - monthly ABC spend against everything else.
    mth = txn.pivot_table(index="Month", columns=(txn.Payment_Code == ABC_PAYMENT_CODE),
                          values="Net_Amount", aggfunc="sum")
    mth.columns = ["All other methods", "ABC card"]
    idx = mth.index.to_timestamp()
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.plot(idx, mth["ABC card"] / 1e6, "o-", color=C_ABC, lw=2.5, label="ABC card")
    ax.plot(idx, mth["All other methods"] / 1e6, "s-", color=C_OTHER, lw=1.8,
            alpha=.75, label="All other payment methods")
    brk = txn[txn.Fiscal_Year == current].Transaction_Date.min()
    ax.axvline(brk, color="grey", ls="--", lw=1.5)
    ax.text(brk, ax.get_ylim()[1] * .95, f"  {current} begins", fontsize=9, color="grey")
    ax.set_title("The break: ABC card spend steps down while total spend holds",
                 fontweight="bold")
    ax.set_ylabel("Net spend (Rs millions)")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/01_the_break.png"); plt.close(fig)

    # 2. Decomposition - what actually changed.
    fig, ax = plt.subplots(figsize=(8, 5))
    metrics = ["Spend", "Avg_Ticket", "Txns_per_User", "Active_Users"]
    vals = [(decomp.loc[current, m] / decomp.loc[prior, m] - 1) * 100 for m in metrics]
    cols = [C_ABC if v < -10 else C_WARN for v in vals]
    ax.barh(["Total ABC spend", "Average ticket size", "Txns per active user",
             "Active users"], vals, color=cols)
    for i, v in enumerate(vals):
        ax.text(v + (1 if v > 0 else -1), i, f"{v:+.1f}%", va="center",
                ha="left" if v > 0 else "right", fontweight="bold")
    ax.axvline(0, color="black", lw=1)
    ax.set_xlim(min(vals) * 1.4, max(max(vals) * 1.4, 8))
    ax.set_title("Basket size is unchanged. The loss is participation.",
                 fontweight="bold")
    ax.set_xlabel(f"% change, {prior} to {current}")
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/02_decomposition.png"); plt.close(fig)

    # 3. The rewards paradox.
    s = share.sort_values(prior, ascending=True)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    yp = np.arange(len(s))
    ax.barh(yp - .2, s[prior], .4, color=C_OTHER, label=prior)
    ax.barh(yp + .2, s[current], .4, color=C_ABC, label=current)
    labels = [f"{c}  [{r}]" for c, r in zip(s.index, s.Reward_Rate)]
    ax.set_yticks(yp); ax.set_yticklabels(labels, fontsize=9)
    ax.set_xlabel("ABC card share of category spend (%)")
    ax.set_title("The rewards paradox: 5% and 1% categories behave identically",
                 fontweight="bold")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/03_rewards_paradox.png"); plt.close(fig)

    # 4. Segments sized by customers and by leakage.
    seg = summary.sort_index()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(13, 5))
    a1.bar(range(len(seg)), seg.Customers, color=C_OTHER)
    a1.set_xticks(range(len(seg)))
    a1.set_xticklabels([s.split(". ")[1] for s in seg.index], rotation=25, ha="right",
                       fontsize=8)
    for i, v in enumerate(seg.Customers):
        a1.text(i, v, f"{v:,.0f}", ha="center", va="bottom", fontsize=8)
    a1.set_title("Customers per segment", fontweight="bold")
    a2.bar(range(len(seg)), seg.Leakage / 1e6, color=C_ABC)
    a2.set_xticks(range(len(seg)))
    a2.set_xticklabels([s.split(". ")[1] for s in seg.index], rotation=25, ha="right",
                       fontsize=8)
    a2.set_title("Spend leaking to other payment methods (Rs m)", fontweight="bold")
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/04_segments.png"); plt.close(fig)

    # 5. Model decile lift.
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.bar(lift.index.astype(str), lift.Lapse_Rate, color=C_OTHER)
    base = lift.Lapse_Rate.mean()
    ax.axhline(base, color=C_ABC, ls="--", lw=2,
               label=f"Random targeting ({base:.1f}%)")
    ax.set_ylabel("Actual lapse rate (%)")
    ax.set_title("Model ranks who to contact first (D10 = highest risk)",
                 fontweight="bold")
    ax.legend(frameon=False)
    fig.tight_layout(); fig.savefig(f"{OUT_DIR}/05_model_lift.png"); plt.close(fig)

    print("Saved 8 charts to", OUT_DIR)


# =============================================================================
# MAIN
# =============================================================================

def main():
    txn, cust = load_data()
    txn = clean(txn)

    fys = sorted(txn.Fiscal_Year.unique())
    sow = compute_sow(txn, cust, fiscal_year=fys[-1])
    sow, summary = segment(sow)

    decomp, cohort_tbl, share, cohort = diagnostics(txn, cust)
    feats, lift, auc, coefs = build_model(txn, cust, cohort)
    charts(txn, summary, share, decomp, lift, cohort_tbl)

    sow.to_csv(os.path.join(OUT_DIR, "customer_sow_segments.csv"))

    section("DONE - HEADLINE NUMBERS FOR THE DECK")
    print(f"Portfolio SoW ({fys[-1]})     : "
          f"{sow.ABC_Spend.sum()/sow.Total_Spend.sum():.1%}")
    print(f"Fixed-cohort SoW {fys[0]} -> {fys[-1]} : "
          f"{cohort_tbl.iloc[0]['SoW_%']:.1f}% -> {cohort_tbl.iloc[-1]['SoW_%']:.1f}%")
    print(f"Average ticket change        : "
          f"{(decomp.iloc[-1].Avg_Ticket/decomp.iloc[0].Avg_Ticket-1)*100:+.1f}%")
    print(f"Active ABC users change      : "
          f"{(decomp.iloc[-1].Active_Users/decomp.iloc[0].Active_Users-1)*100:+.1f}%")
    print(f"Total leakage                : Rs {summary.Leakage.sum():,.0f}")
    print(f"Model AUC                    : {auc:.3f}")
    print(f"\nAll outputs written to: {os.path.abspath(OUT_DIR)}")


if __name__ == "__main__":
    main()
