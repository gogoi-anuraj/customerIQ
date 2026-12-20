-- What the assistant is allowed to see. Every name starts with ai_.
-- etl/build_assistant_tables.py runs this file for you.
-- Nothing here goes past 31 August 2011, the date the whole app is "as of".
-- Large summaries are stored as tables, so that questions are answered quickly.

CREATE TABLE IF NOT EXISTS ai_orders (
  invoice_no  VARCHAR(10) PRIMARY KEY,
  customer_id INT UNSIGNED NOT NULL,
  country     VARCHAR(40) NOT NULL,
  order_type  VARCHAR(20) NOT NULL,
  order_date  DATE NOT NULL,
  amount      DECIMAL(14,2) NOT NULL,
  n_products  INT UNSIGNED NOT NULL,
  KEY ix_ai_orders_customer (customer_id, order_date),
  KEY ix_ai_orders_date (order_date)
);
DELETE FROM ai_orders;
INSERT INTO ai_orders (invoice_no, customer_id, country, order_type, order_date, amount, n_products)
SELECT o.invoice_no, o.customer_id, c.country, o.invoice_type, o.order_date, o.amount, o.n_products
FROM v_customer_orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.order_date <= '2011-08-31';

CREATE TABLE IF NOT EXISTS ai_monthly_sales (
  month_start               DATE PRIMARY KEY,
  net_sales_all             DECIMAL(14,2) NOT NULL,
  net_sales_known_customers DECIMAL(14,2) NOT NULL
);
DELETE FROM ai_monthly_sales;
INSERT INTO ai_monthly_sales (month_start, net_sales_all, net_sales_known_customers)
SELECT month_start, net_sales_all, net_sales_known_customers
FROM v_monthly_sales
WHERE month_start <= '2011-08-01';

CREATE TABLE IF NOT EXISTS ai_product_sales (
  month_start DATE NOT NULL,
  stock_code  VARCHAR(20) NOT NULL,
  description VARCHAR(255) NULL,
  net_units   INT NOT NULL,
  net_sales   DECIMAL(14,2) NOT NULL,
  PRIMARY KEY (month_start, stock_code),
  KEY ix_ai_product (description)
);
DELETE FROM ai_product_sales;
INSERT INTO ai_product_sales (month_start, stock_code, description, net_units, net_sales)
SELECT CAST(DATE_FORMAT(i.invoiced_at, '%Y-%m-01') AS DATE) AS month_start,
       l.stock_code, p.description, SUM(l.quantity), SUM(l.quantity * l.unit_price)
FROM invoices i
JOIN invoice_lines l ON l.invoice_no = i.invoice_no
JOIN products p      ON p.stock_code = l.stock_code
WHERE p.is_product
  AND l.unit_price > 0
  AND i.invoiced_at < '2011-09-01'
  AND ((i.invoice_type = 'sale' AND l.quantity > 0)
       OR i.invoice_type = 'cancellation')
GROUP BY month_start, l.stock_code, p.description;

-- Only dates whose 90-day outcome was already known on 31 August 2011.
CREATE OR REPLACE VIEW ai_churn AS
SELECT cutoff_date, active_customers, churned_customers, churn_rate
FROM v_churn_by_month
WHERE cutoff_date <= '2011-05-31';

CREATE OR REPLACE VIEW ai_churn_by_segment AS
SELECT l.cutoff_date, s.segment_name,
       COUNT(*)                  AS active_customers,
       SUM(l.is_churn)           AS churned_customers,
       ROUND(AVG(l.is_churn), 4) AS churn_rate
FROM churn_labels l
JOIN customer_segments s ON s.customer_id = l.customer_id
                        AND s.cutoff_date = l.cutoff_date
                        AND s.segment_version = 'kmeans_v1'
WHERE l.cutoff_date <= '2011-05-31'
GROUP BY l.cutoff_date, s.segment_name;

CREATE OR REPLACE VIEW ai_customer_scores AS
SELECT customer_id, country, segment_name, churn_probability, risk_level, net_spend_180d
FROM v_scored_customers;

CREATE OR REPLACE VIEW ai_score_reasons AS
SELECT v.customer_id, e.feature_name, e.feature_value, e.shap_value
FROM prediction_explanations e
JOIN v_scored_customers v ON v.prediction_id = e.prediction_id;
