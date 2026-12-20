# Risk levels and segments

## Risk levels
Customers are ranked by churn probability. High risk is the top 20% of active customers, medium is the next 30%, and low is the remaining 50%. Rank is used instead of fixed limits because churn rates change with the season. In the final test, 69% of high-risk customers churned, compared with 20% of low-risk customers.

## Customer segments
Segments describe how customers buy. They were found with K-Means, using days since the last order, number of days with an order, and net spend in the last 180 days. The groups overlap, so treat them as a useful description and not as hard facts.

## Meaning of each segment
Loyal, high value: order often, ordered recently and spend the most. Good but cooling: spend well, but have not ordered recently and are going quiet. Recent, small: ordered recently but spend little, often after only one or two orders. Fading, low value: have not ordered for a long time and spend little.

## Reasons for a score
The table ai_score_reasons has one row per feature for each customer. A shap_value above 0 raised the churn score and one below 0 lowered it. The biggest factor raising a customer's score is the row with the highest shap_value for that customer. A value that is only above 0 is one factor, not necessarily the biggest.

## Feature names
recency_days: days since the last order. tenure_days: days since the first order, up to 365. purchase_days_180d and purchase_days_90d: days with an order in the last 180 or 90 days. avg_gap_days: usual gap between orders, empty for one-time buyers. recency_vs_usual_gap: current silence compared with the usual gap. net_spend_180d: net spend in the last 180 days. avg_order_value_180d, avg_products_180d, cancellations_180d: averages and counts over 180 days. is_uk: 1 for customers in the United Kingdom.
