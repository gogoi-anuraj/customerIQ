-- One row of features per active customer, using only orders up to @cutoff.
-- ml/features.py sets @cutoff and runs this file for every month-end.
-- To try it by hand, run this first:  SET @cutoff = DATE('2011-05-31')

WITH orders AS (
  SELECT * FROM v_customer_orders
  WHERE order_date <= @cutoff
),
purchase_days AS (          -- several invoices on one day count once
  SELECT customer_id, order_date,
         LAG(order_date) OVER (PARTITION BY customer_id ORDER BY order_date) AS prev_date
  FROM orders
  WHERE invoice_type = 'sale'
  GROUP BY customer_id, order_date
),
rhythm AS (
  SELECT customer_id,
         DATEDIFF(@cutoff, MAX(order_date))               AS recency_days,
         LEAST(DATEDIFF(@cutoff, MIN(order_date)), 365)   AS tenure_days,
         SUM(order_date > @cutoff - INTERVAL 180 DAY)     AS purchase_days_180d,
         SUM(order_date > @cutoff - INTERVAL 90 DAY)      AS purchase_days_90d,
         AVG(DATEDIFF(order_date, prev_date))             AS avg_gap_days
  FROM purchase_days
  GROUP BY customer_id
),
money AS (
  SELECT customer_id,
         SUM(amount)                                      AS net_spend_180d,
         COALESCE(AVG(CASE WHEN invoice_type = 'sale'
                           THEN amount END), 0)           AS avg_order_value_180d,
         COALESCE(AVG(CASE WHEN invoice_type = 'sale'
                           THEN n_products END), 0)       AS avg_products_180d,
         SUM(invoice_type = 'cancellation')               AS cancellations_180d
  FROM orders
  WHERE order_date > @cutoff - INTERVAL 180 DAY
  GROUP BY customer_id
)
SELECT r.*,
       r.recency_days / r.avg_gap_days                    AS recency_vs_usual_gap,
       m.net_spend_180d, m.avg_order_value_180d,
       m.avg_products_180d, m.cancellations_180d,
       c.country = 'United Kingdom'                       AS is_uk
FROM rhythm r
JOIN money m     ON m.customer_id = r.customer_id
JOIN customers c ON c.customer_id = r.customer_id
WHERE r.recency_days < 180;
