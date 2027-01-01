-- Un code identifie un article par son format et sa valeur exacte.
-- Ne jamais écraser les quantités d'une base déjà utilisée.
INSERT INTO articles (format, code, designation, quantite) VALUES
 ('QR', 'ART-001', 'Capteur de proximité inductif', 25),
 ('QR', 'ART-002', 'Vérin pneumatique double effet', 10),
 ('QR', 'ART-001 ', 'Capteur de proximité étanche', 6),
 ('QR', 'https://idemia-mobile-id.com/testqr-success', 'Badge de contrôle', 12),
 ('QR', '0001234567895', 'Étiquette de contrôle QR', 0),
 ('EAN13', '0001234567895', 'Boîtier de commande', 5),
 ('EAN13', '4002911811894', 'Consommable de production', 18),
 ('EAN13', '8412345678905', 'Boîte de vis M6', 20),
 ('EAN13', '5901234123457', 'Moteur pas-à-pas NEMA 17', 8)
ON CONFLICT (format, code) DO NOTHING;
