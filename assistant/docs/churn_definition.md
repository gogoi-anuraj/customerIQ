# Churn definition

## What churn means
An active customer has churned if they place no order in the 90 days after a given date, called the cutoff date. Active means they ordered at least once in the 180 days up to the cutoff. Cancellations do not count as orders. Customers never cancel a contract with this shop, so churn means "has gone quiet", not "has left for ever".

## Active customers
A customer is active on a date if they placed an order in the 180 days up to that date. In the table ai_churn, active_customers gives the number for each cutoff date up to 31 May 2011. For 31 August 2011, the active customers are the ones in ai_customer_scores, with one row each. Counting everyone in ai_orders is wrong, because it includes people who stopped ordering long ago.

## Customers who stayed
Every active customer either churned or ordered again within 90 days. So the number who ordered again is active_customers minus churned_customers, and the share who ordered again is 1 minus churn_rate.

## Why 90 days
Half of all repeat orders arrive within 32 days, and 80% arrive within 88 days. A customer who is silent for 90 days is therefore behaving unusually. The period is also short enough for the shop to act while the customer may still return.

## Do churned customers come back
Many do. Of the customers labelled as churned on 31 May 2010, about 63% ordered again at some point before the data ends in December 2011. Churn therefore means "will not order in the next 90 days". It does not mean the customer is lost for ever.

## Churn is seasonal
Shops stock up before Christmas. After August many customers return to order, so churn is low, at about 38%. After November they already have their stock and go quiet, so churn is high, at about 62%. This is the season, not a change in service.

## Comparing churn rates fairly
Because churn is seasonal, only compare a month-end with the same month-end one year earlier. Comparing with the month before is misleading. The latest known churn rate is for 31 May 2011, so its fair comparison is 31 May 2010.
