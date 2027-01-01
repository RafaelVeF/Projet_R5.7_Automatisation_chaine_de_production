\set ON_ERROR_STOP on
\getenv app_password STOCK_PASSWORD
CREATE ROLE stock_api LOGIN PASSWORD :'app_password';
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
CREATE TABLE articles (
    format text NOT NULL CHECK (format IN ('QR', 'EAN13')),
    code text COLLATE "C" NOT NULL CHECK (code <> ''),
    designation text NOT NULL,
    quantite integer NOT NULL CHECK (quantite >= 0),
    PRIMARY KEY (format, code)
);
GRANT USAGE ON SCHEMA public TO stock_api;
GRANT SELECT, UPDATE (quantite) ON articles TO stock_api;

\i /opt/catalogue.sql
