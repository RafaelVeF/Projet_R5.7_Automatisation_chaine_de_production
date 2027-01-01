# Repère – mémo pour notre binôme

On peut consulter un article, faire une entrée ou une sortie de stock. On saisit le code à la main ou on importe une photo. Après un mouvement, le formulaire revient en consultation pour éviter une deuxième écriture par erreur.

## Pour la démo

Depuis `monorepo-stock`, avec Docker Desktop lancé, exécuter `python projet.py start` puis ouvrir [localhost:8080](http://localhost:8080). La commande reconstruit les services et ajoute les références manquantes sans réinitialiser le stock.

| Fichier à importer | Article | Stock initial |
|---|---|---:|
| `examples/ART-001.png` | Capteur de proximité inductif | 25 |
| `examples/EAN13.png` | Boîtier de commande | 5 |
| `examples/qr-code.png` | Badge de contrôle | 12 |
| `examples/code-barre-test.png` | Boîte de vis M6 | 20 |
| `../20260924_153249.jpg` (dépôt Git) | Consommable de production | 18 |

Sur une base neuve, importer le boîtier, sortir 4 unités puis consulter l’EAN-13 `0001234567895` au clavier. Il reste 1 unité. Une deuxième sortie de 4 est refusée.

## Qui fait quoi

| Service | Techno et rôle |
|---|---|
| web | React affiche le formulaire et la fiche. Nginx transmet la demande à l’ambassadeur. Seul le port 8080 est accessible depuis le PC. |
| ambassadeur | Python et FastAPI vérifient la demande, appellent les deux API internes puis renvoient le résultat. |
| post-traitement | Python, OpenCV et ZBar lisent l’image. Pour un EAN-13, le service vérifie aussi le chiffre de contrôle. |
| datawarehouse | L’API C# / .NET 8 consulte le cache ou la base et gère les mouvements. |
| postgres | PostgreSQL conserve les quantités. Une seule requête vérifie le stock et déduit la sortie, même si deux demandes arrivent ensemble. |
| redis | Les fiches restent en cache 60 secondes au maximum. Un mouvement confirmé invalide la fiche. Si Redis tombe, la base prend le relais. |

## Ce qu’on a changé et comment l’expliquer

- On peut saisir un code ou déposer une photo. L’aperçu permet de vérifier l’image avant l’envoi. La fiche reste visible quand on change l’opération ou la quantité.
- On a séparé la lecture des codes, les essais de rotation et la vérification des fiches. Si la lecture échoue, le service réessaie à −20° puis +20°. Garder un seul code entier et net sur un JPEG ou PNG de 5 Mio maximum.
- On a converti les deux WebP du dépôt en vrais PNG dans `examples/`. Utiliser ces copies pour la démo.
- Le nom de l’image ne compte pas. La recherche utilise **le format et la valeur exacte**. Le QR `0001234567895` et l’EAN du même numéro désignent deux articles différents. Une URL dans un QR reste du texte.
- Pour un nouvel article, ajouter une ligne dans [catalogue.sql](monorepo-stock/database/catalogue.sql) avec le format, la valeur, le nom et la quantité initiale, puis relancer `python projet.py start`. On peut ensuite imprimer le code ou le photographier. Un code inconnu ne crée aucune fiche.

## Tests

Arrêter la démo avec `docker compose down` pour libérer le port 8080. Lancer `python projet.py test` pour les suites Python, JavaScript, C# et Docker, puis `python projet.py start` pour reprendre la démo. Les [essais manuels](monorepo-stock/tests/RECETTE.md) couvrent aussi le cache, les pannes et la persistance.
