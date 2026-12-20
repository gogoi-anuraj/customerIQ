-- What does an index do? Run these two queries in MySQL Workbench, one at a time.
-- Both find the same orders. Compare the "actual time" and "rows" in the output.

-- 1. Without the index: MySQL reads every invoice to find a few.
EXPLAIN ANALYZE
SELECT invoice_no, invoiced_at
FROM invoices IGNORE INDEX (ix_invoices_customer)
WHERE customer_id = 12347 AND invoice_type = 'sale';

-- 2. With the index: MySQL goes straight to this customer's invoices.
EXPLAIN ANALYZE
SELECT invoice_no, invoiced_at
FROM invoices
WHERE customer_id = 12347 AND invoice_type = 'sale';
