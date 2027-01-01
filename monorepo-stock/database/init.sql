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

INSERT INTO articles VALUES
 ('QR', 'ART-001', 'Capteur de proximité inductif', 25),
 ('QR', 'ART-002', 'Vérin pneumatique double effet', 10),
 ('QR', 'ART-001 ', 'Capteur de proximité étanche', 6),
 ('QR', 'https://idemia-mobile-id.com/testqr-success', 'Badge de contrôle', 12),
 ('QR', '0001234567895', 'Étiquette de contrôle QR', 0),
 ('EAN13', '0001234567895', 'Boîtier de commande', 5),
 ('EAN13', '4002911811894', 'Consommable de production', 18),
 ('EAN13', '5901234123457', 'Moteur pas-à-pas NEMA 17', 8);
