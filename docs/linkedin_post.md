For a fixed cohort of 18,070 co-branded cardholders, Share of Wallet fell from 43.0% to 24.4% — while the same customers' total spend at the merchant declined by just 2.7%.

That raised a more interesting question than “Why did card spend fall?”

**Were customers shopping less, or simply paying differently?**

As part of the Synchrony Analytics Hackathon, I worked independently on a customer and credit-card analytics case study using 446,425 transaction records and 45,000 customer profiles across two fiscal years.

I used Python to:
• prepare and connect the customer, transaction and lookup data;
• calculate Share of Wallet within active-card windows;
• compare a fixed cohort across FY2025 and FY2026;
• analyse payment-method shifts and category-level patterns;
• segment cardholders by Share of Wallet; and
• develop recommendations for checkout interventions and targeted retention.

One important finding: net spend on the co-branded card declined 32.7%, while debit-card and other-bank credit-card spend increased 16.7% and 12.6%, respectively.

The takeaway was that a retention strategy should start by understanding the payment decision — not by assuming customers have stopped shopping.

The analysis is observational: it identifies a sharp change around the fiscal-year boundary, but the available data does not establish the operational cause. I have documented the limitations and model-validation caveat in the repository.

I built this project end-to-end as a solo hackathon submission, from data preparation and analysis through modelling, recommendations and presentation.

**Project and case study:** https://github.com/Mandar-K010/credit-card-share-of-wallet-analysis

For those working in payments or customer analytics: what would you investigate first when merchant spend stays broadly stable but a card’s Share of Wallet drops sharply?

#DataAnalytics #CustomerAnalytics #Payments #Python #BusinessAnalytics
