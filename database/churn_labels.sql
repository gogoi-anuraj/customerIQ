-- Churn labels for one cutoff date.
-- Active:  ordered in the 180 days up to and including the cutoff.
-- Churned: active, but placed no order in the 90 days after the cutoff.
-- etl/build_labels.py sets @cutoff and runs this file for every month-end.
-- To try it by hand, run this first:  SET @cutoff = DATE('2011-05-31')

INSERT INTO churn_labels (cutoff_date, customer_id, is_churn)
SELECT @cutoff, active.customer_id, returned.customer_id IS NULL
FROM (
  SELECT DISTINCT customer_id
  FROM v_customer_orders
  WHERE invoice_type = 'sale'
    AND order_date >  @cutoff - INTERVAL 180 DAY
    AND order_date <= @cutoff
) active
LEFT JOIN (
  SELECT DISTINCT customer_id
  FROM v_customer_orders
  WHERE invoice_type = 'sale'
    AND order_date >  @cutoff
    AND order_date <= @cutoff + INTERVAL 90 DAY
) returned ON returned.customer_id = active.customer_id
ON DUPLICATE KEY UPDATE is_churn = (returned.customer_id IS NULL);
