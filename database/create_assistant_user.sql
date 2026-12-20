-- Run this once as the MySQL root user, AFTER python -m etl.build_assistant_tables.
-- Replace choose_another_password, and put the same one in .env as DB_ASSISTANT_PASSWORD.
-- Select customeriq as the default database first, or run this line:
USE customeriq;

CREATE USER IF NOT EXISTS 'customeriq_assistant'@'localhost' IDENTIFIED BY 'choose_another_password';
ALTER USER 'customeriq_assistant'@'localhost' IDENTIFIED BY 'choose_another_password';

-- This account can read these seven things. It cannot change anything,
-- and it cannot see any other table.
GRANT SELECT ON customeriq.ai_orders           TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_monthly_sales    TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_product_sales    TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_churn            TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_churn_by_segment TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_customer_scores  TO 'customeriq_assistant'@'localhost';
GRANT SELECT ON customeriq.ai_score_reasons    TO 'customeriq_assistant'@'localhost';
