# Retention planner

## What the planner does
The planner chooses which customers to contact. It ranks them by expected gain: churn probability, times the chance that contact works, times the profit expected from the customer over 90 days, minus the cost of contact.

## Planner assumptions
Three numbers are assumptions, not facts from the data: the cost of contacting a customer (£5 by default), the success rate (10% by default) and the gross margin (40% by default). A real business should replace them with its own figures.

## How well the planner works
Choosing 200 customers by risk and spend together covered about £138,000 of spend from customers who then churned. Choosing the 200 highest spenders covered about £80,000, and a random choice about £39,000.

## At-risk spend
At-risk spend is the previous 180-day spend of customers who then churned. It is not money saved. The data has no record of contacting customers, so it cannot show how many would have stayed. An experiment would be needed to measure that.
