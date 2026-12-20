# Model notes

## What the model does
The churn model is an XGBoost model. It uses 11 features about each customer's orders to estimate the probability that they will place no order in the next 90 days.

## How accurate the model is
In the final test on 31 August 2011, the model's ROC-AUC was 0.771. This means that, given one customer who churned and one who did not, it ranks the churned customer as riskier about 77% of the time. A simple rule based on days since the last order scored 0.657. Guessing would score 0.5.

## How the model was tested
The model was trained only on dates up to 31 May 2011 and tested once on 31 August 2011, a later period it had never seen. Training stopped 90 days before the test date, so that no training label depended on events after it. Choices between models were made on three earlier dates, not on the test.

## Seasonal adjustment
The model ranks customers well in every season, but its average prediction can be too high or too low because churn changes through the year. All probabilities are therefore shifted by the same amount, so that their average matches the churn rate in the same month last year. For 31 August 2011 that was August 2010, about 38%. The order of the customers does not change.

## What SHAP values tell us
A SHAP value shows how much one feature moved one customer's churn score. A positive value raised the score and a negative value lowered it. SHAP explains how the model reached its answer. It does not prove what causes a customer to leave.

## Limits of the model
The model knows only about past orders. It knows nothing about prices, competitors or complaints. The data is from 2009 to 2011, so results should not be applied to a business today without training on new data.
