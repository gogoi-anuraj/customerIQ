-- Views for questions we ask often. etl/build_labels.py runs this file for you.

-- Net sales by month, including manual refunds and discounts, with and without rows that have no customer ID.
CREATE OR REPLACE VIEW v_monthly_sales AS
SELECT CAST(DATE_FORMAT(i.invoiced_at, '%Y-%m-01') AS DATE) AS month_start,
       ROUND(SUM(l.quantity * l.unit_price), 2)             AS net_sales_all,
       ROUND(SUM(CASE WHEN i.customer_id IS NOT NULL
                      THEN l.quantity * l.unit_price
                      ELSE 0 END), 2)                       AS net_sales_known_customers,
       COUNT(DISTINCT i.customer_id)                        AS known_customers
FROM invoices i
JOIN invoice_lines l ON l.invoice_no = i.invoice_no
JOIN products p      ON p.stock_code = l.stock_code
WHERE (p.is_product OR p.stock_code IN ('M', 'D'))
  AND l.unit_price > 0
  AND ((i.invoice_type = 'sale' AND l.quantity > 0)
       OR i.invoice_type = 'cancellation')
GROUP BY month_start;

-- Churn rate for each cutoff date.
CREATE OR REPLACE VIEW v_churn_by_month AS
SELECT cutoff_date,
       COUNT(*)                AS active_customers,
       SUM(is_churn)           AS churned_customers,
       ROUND(AVG(is_churn), 4) AS churn_rate
FROM churn_labels
GROUP BY cutoff_date;

-- Everything the app needs to know about each scored customer, in one row.
CREATE OR REPLACE VIEW v_scored_customers AS
SELECT p.prediction_id, p.customer_id, p.cutoff_date, c.country,
       p.churn_probability, p.risk_level, s.segment_name,
       CAST(e.feature_value AS DECIMAL(14, 2)) AS net_spend_180d
FROM predictions p
JOIN model_versions m          ON m.model_version_id = p.model_version_id
JOIN customers c               ON c.customer_id = p.customer_id
JOIN customer_segments s       ON s.customer_id = p.customer_id
                              AND s.cutoff_date = p.cutoff_date
                              AND s.segment_version = 'kmeans_v1'
JOIN prediction_explanations e ON e.prediction_id = p.prediction_id
                              AND e.feature_name = 'net_spend_180d'
WHERE m.model_name = 'churn_v1';
