# Query examples

## How many customers in Spain ordered in the first half of 2011?
```sql
SELECT COUNT(DISTINCT customer_id) FROM ai_orders
WHERE order_type = 'sale' AND country = 'Spain'
  AND order_date BETWEEN '2011-01-01' AND '2011-06-30'
```
Only sales count as orders.

## How much did customer 13135 spend in total, net?
```sql
SELECT SUM(amount) FROM ai_orders WHERE customer_id = 13135
```
Every order type is included, because refunds are negative amounts.

## Which month of 2010 had the most orders?
```sql
SELECT DATE_FORMAT(order_date, '%Y-%m') AS month FROM ai_orders
WHERE order_type = 'sale' AND YEAR(order_date) = 2010
GROUP BY month ORDER BY COUNT(*) DESC LIMIT 1
```
Cancellations are left out when counting orders.

## What is the main factor raising the score of customer 14459?
```sql
SELECT feature_name FROM ai_score_reasons
WHERE customer_id = 14459 ORDER BY shap_value DESC LIMIT 1
```
The biggest factor has the highest shap_value.

## How many customers in each country are at medium risk?
```sql
SELECT country, COUNT(*) AS customers FROM ai_customer_scores
WHERE risk_level = 'medium' GROUP BY country ORDER BY customers DESC
```
One row per active customer, so a plain count is right.

## What was the churn rate of each segment at the end of March 2011?
```sql
SELECT segment_name, churn_rate FROM ai_churn_by_segment
WHERE cutoff_date = '2011-03-31'
```
Cutoff dates are always the last day of a month.
