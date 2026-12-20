CREATE DATABASE IF NOT EXISTS customeriq;

CREATE USER IF NOT EXISTS 'customeriq_app'@'localhost' IDENTIFIED BY 'customeriq1234';

-- This account can work inside the customeriq database, and nowhere else.
GRANT ALL PRIVILEGES ON customeriq.* TO 'customeriq_app'@'localhost';
