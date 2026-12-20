-- All CustomerIQ tables. etl/load.py runs this file for you.

CREATE TABLE IF NOT EXISTS customers (
  customer_id INT UNSIGNED PRIMARY KEY,
  country     VARCHAR(40) NOT NULL
);

CREATE TABLE IF NOT EXISTS products (
  stock_code  VARCHAR(20) PRIMARY KEY,
  description VARCHAR(255) NULL,
  is_product  BOOLEAN NOT NULL          -- FALSE for postage, fees, samples
);

CREATE TABLE IF NOT EXISTS invoices (
  invoice_no   VARCHAR(10) PRIMARY KEY,
  customer_id  INT UNSIGNED NULL,       -- NULL when the source has no ID
  invoiced_at  DATETIME NOT NULL,
  invoice_type ENUM('sale','cancellation','adjustment') NOT NULL,
  KEY ix_invoices_customer (customer_id, invoice_type, invoiced_at),
  CONSTRAINT fk_invoice_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE IF NOT EXISTS invoice_lines (
  invoice_no VARCHAR(10) NOT NULL,
  line_no    SMALLINT UNSIGNED NOT NULL,
  stock_code VARCHAR(20) NOT NULL,
  quantity   INT NOT NULL,
  unit_price DECIMAL(12,4) NOT NULL,
  PRIMARY KEY (invoice_no, line_no),
  CONSTRAINT fk_line_invoice FOREIGN KEY (invoice_no) REFERENCES invoices (invoice_no),
  CONSTRAINT fk_line_product FOREIGN KEY (stock_code) REFERENCES products (stock_code)
);

-- One row per customer per invoice.
-- Manual (M) and Discount (D) lines count towards the money, because many
-- refunds are recorded that way. An invoice with no real products is marked
-- 'manual', so it is never counted as an order or a cancellation.
CREATE OR REPLACE VIEW v_customer_orders AS
SELECT i.customer_id, i.invoice_no,
       CASE WHEN SUM(p.is_product) = 0 THEN 'manual'
            ELSE i.invoice_type END   AS invoice_type,
       DATE(i.invoiced_at)            AS order_date,
       SUM(l.quantity * l.unit_price) AS amount,
       COUNT(DISTINCT CASE WHEN p.is_product
                           THEN l.stock_code END) AS n_products
FROM invoices i
JOIN invoice_lines l ON l.invoice_no = i.invoice_no
JOIN products p      ON p.stock_code = l.stock_code
WHERE i.customer_id IS NOT NULL
  AND (p.is_product OR p.stock_code IN ('M', 'D'))
  AND l.unit_price > 0
  AND ((i.invoice_type = 'sale' AND l.quantity > 0)
       OR i.invoice_type = 'cancellation')
GROUP BY i.customer_id, i.invoice_no, i.invoice_type, DATE(i.invoiced_at);

CREATE TABLE IF NOT EXISTS churn_labels (
  cutoff_date DATE NOT NULL,
  customer_id INT UNSIGNED NOT NULL,
  is_churn    BOOLEAN NOT NULL,
  PRIMARY KEY (cutoff_date, customer_id),
  CONSTRAINT fk_label_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE IF NOT EXISTS customer_segments (
  cutoff_date     DATE NOT NULL,
  customer_id     INT UNSIGNED NOT NULL,
  segment_version VARCHAR(20) NOT NULL,
  segment_name    VARCHAR(40) NOT NULL,
  PRIMARY KEY (segment_version, cutoff_date, customer_id),
  CONSTRAINT fk_segment_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE IF NOT EXISTS model_versions (
  model_version_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  model_name       VARCHAR(50) NOT NULL,
  feature_version  VARCHAR(20) NOT NULL,
  last_train_cutoff DATE NOT NULL,
  threshold        DECIMAL(8,6) NOT NULL,
  metrics          JSON NOT NULL,
  created_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS predictions (
  prediction_id     BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  model_version_id  INT UNSIGNED NOT NULL,
  customer_id       INT UNSIGNED NOT NULL,
  cutoff_date       DATE NOT NULL,
  churn_probability DECIMAL(8,6) NOT NULL,
  risk_level        ENUM('low','medium','high') NOT NULL,
  predicted_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_prediction (model_version_id, cutoff_date, customer_id),
  CONSTRAINT fk_pred_model FOREIGN KEY (model_version_id) REFERENCES model_versions (model_version_id),
  CONSTRAINT fk_pred_customer FOREIGN KEY (customer_id) REFERENCES customers (customer_id)
);

CREATE TABLE IF NOT EXISTS prediction_explanations (
  prediction_id BIGINT UNSIGNED NOT NULL,
  feature_name  VARCHAR(60) NOT NULL,
  feature_value VARCHAR(60) NULL,
  shap_value    DOUBLE NOT NULL,
  PRIMARY KEY (prediction_id, feature_name),
  CONSTRAINT fk_expl_pred FOREIGN KEY (prediction_id) REFERENCES predictions (prediction_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS assistant_query_log (
  query_id      BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  question      TEXT NOT NULL,
  route         ENUM('sql','docs','both','refused') NOT NULL,
  generated_sql TEXT NULL,
  status        ENUM('ok','rejected','error','timeout') NOT NULL,
  row_count     INT UNSIGNED NULL,
  latency_ms    INT UNSIGNED NULL,
  created_at    DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
