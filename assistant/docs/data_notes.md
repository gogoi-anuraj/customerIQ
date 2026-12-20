# Data notes

## What counts as an order
An order is a row in ai_orders where order_type is 'sale'. The table also holds cancellations and manual corrections, which are not orders. Always filter on order_type = 'sale' when counting orders, counting customers who ordered, finding a first or last order date, or counting days with an order.

## Average order value
The average order value is the average amount of orders only, so use order_type = 'sale'. Including cancellations would make it too low, because their amounts are negative.

## Net spend and net sales
Net means after cancellations, refunds and discounts. To get net spend, add up the amount of every row in ai_orders, of all order types, because money returned is already negative. Do not filter on order_type for net spend. Net sales in ai_monthly_sales and ai_product_sales are already net.

## Manual corrections
Some refunds and discounts were typed in by hand, without naming a product. They have order_type 'manual'. They change how much a customer really spent, so they count towards net spend. They are not orders. For example, customer 15098 had an order of £38,970 that was refunded by hand three minutes later.

## Sales with no customer ID
Some sales were recorded without a customer ID, about 14% of net sales. They are real sales, so they belong in the shop's total: use net_sales_all. They cannot be linked to a customer, so they are missing from ai_orders, from churn and from customer analysis. The column net_sales_known_customers leaves them out.

## Dates covered
The assistant's data runs from 1 December 2009 to 31 August 2011, the date on which customers were scored. Churn rates are known only up to 31 May 2011, because each one needs 90 more days to pass.

## Source and cleaning
The data is Online Retail II from the UCI Machine Learning Repository, a real UK online gift shop with many wholesale customers. The source file repeats 1 to 9 December 2010, and the repeated rows were removed. Postage and fees are not counted as products.
