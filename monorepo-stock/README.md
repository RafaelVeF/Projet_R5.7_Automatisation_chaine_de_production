# Repère – Gestion du stock

Projet R5.A.7 de Rafael VENEQUE--FOUGERAY et Baptiste DEVISSCHER, BUT3 Informatique, IUT d’Amiens.

## Test et démarrage rapide

Depuis le dossier contenant ce README, avec Python 3.10+ et Docker Desktop démarré, exécuter les deux commandes dans l’ordre. Le port 8080 doit être libre pour la première.

```powershell
python projet.py test
python projet.py start
```

La première commande récapitule les suites Python, JavaScript, C# et Docker. La seconde démarre les services en arrière-plan et vérifie une consultation sans modifier les quantités. Ouvrir http://localhost:8080 pour les [essais manuels](tests/RECETTE.md). Les journaux détaillés sont dans `logs/`. Pour arrêter les services en conservant les données, utiliser `docker compose down`.

## Démarrage avec Docker seul

Utiliser Docker Desktop en mode conteneurs Linux ou Docker Engine avec Docker Compose v2 récent. La première construction nécessite un accès aux registres Docker, npm, PyPI et NuGet. Libérer le port 8080. Se placer dans le dossier contenant ce README et docker-compose.yml (monorepo-stock dans Git, racine du ZIP).

```sh
docker compose up --build
```

Ouvrir http://localhost:8080. Pour lancer en arrière-plan, utiliser `docker compose up --build -d --wait`. Vérifier les états avec `docker compose ps`, suivre les journaux avec `docker compose logs -f` et arrêter avec `docker compose down`. Le catalogue reste dans le volume stock_v2. Conserver aussi le volume credentials contenant le mot de passe applicatif. Ne pas supprimer ces volumes pour redémarrer.

Aucun .env n’est nécessaire. Le fichier .env.example indique les variables facultatives. Si un ancien .env est présent, les valeurs POSTGRES_DB et COMPOSE_PROJECT_NAME restent prises en compte. Le nom de la base doit rester stable après initialisation. La phase 2 utilise un nouveau volume sans migration automatique de l’ancien prototype.

## Démonstration

1. Sélectionner EAN-13, saisir `0001234567895` puis cliquer sur « Consulter le stock ». Sur une base neuve, le boîtier de commande a 5 unités.
2. Choisir Sortie, indiquer 4 et confirmer. La fiche indique 1. Une nouvelle sortie de 4 est refusée.
3. Importer examples/ART-001.png et consulter le capteur. Le fichier examples/EAN13.png contient le code du boîtier.
4. En saisie QR, comparer ART-001 avec la même valeur suivie d’un espace. Les fiches sont distinctes.

Le dossier `examples/` contient quatre images valides et deux cas de rejet. Essayer aussi `examples/qr-code.png` (badge de contrôle) et `examples/code-barre-test.png` (boîte de vis M6). Ce sont des conversions en PNG des deux WebP du dépôt. Une photo PNG ou JPEG doit contenir un seul code et peser au plus 5 Mio. La limite de résolution est de 24 millions de pixels. Si la première lecture ne donne rien, le service réessaie avec deux rotations de −20° et +20°.

Le format et le contenu du code identifient la fiche dans `database/catalogue.sql`. Pour ajouter un exemple, insérer une ligne dans la liste des valeurs puis lancer `python projet.py start`. Cette commande complète aussi les volumes existants sans modifier les quantités déjà enregistrées. Avec Docker Compose seul, le catalogue est chargé automatiquement à la création de la base.

## Services et contrats

| Service | Écoute interne | Rôle | Réseaux |
|---|---|---|---|
| web | 80 | React, Nginx et relais /api/scan vers l’ambassadeur | entree |
| ambassadeur | 8000 | FastAPI, contrôle des paramètres et orchestration | entree, vision, metier |
| post-traitement | 8000 | FastAPI, OpenCV, Pyzbar et contrôle EAN-13 | vision |
| datawarehouse | 8080 | Data Access .NET 8, Npgsql, gestion du cache et Swagger | metier, donnees, cache |
| postgres | 5432 | PostgreSQL 16, catalogue et contrôle atomique des sorties | donnees |
| redis | 6379 | Redis 7, fiches temporaires pendant 60 s | cache |

Le navigateur utilise uniquement le port 8080 de la boucle locale. Les noms Docker servent aux échanges internes. POST_TRAITEMENT_URL et DATAWAREHOUSE_URL ciblent les API, DB_NAME et DB_PASSWORD_FILE configurent Npgsql, REDIS_HOST configure Redis. Le rôle stock_api est limité à la lecture des articles et à la mise à jour des quantités. Le mot de passe est généré au démarrage puis partagé en lecture seule avec Data Access.

| Requête | Entrée | Sortie |
|---|---|---|
| POST /api/scan | Formulaire avec operation, éventuellement quantite, et soit file, soit format + code | etat, fiche, operation et source en cas de succès |
| POST /api/decode | Formulaire interne avec file ou format + code | etat, format, code |
| POST /api/stocks | JSON interne avec format, code, operation et éventuellement quantite | etat, fiche et source |
| GET /health | API internes | état du processus |

Opérations possibles : consultation, entree et sortie. Pour un mouvement, envoyer une quantité entière de 1 à 2147483647. Formats possibles : QR et EAN13. Envoyer les codes comme chaînes de caractères.

```sh
curl -F "format=EAN13" -F "code=0001234567895" -F "operation=consultation" http://localhost:8080/api/scan
curl -F "file=@examples/ART-001.png" -F "operation=entree" -F "quantite=2" http://localhost:8080/api/scan
```

Sous Windows, utiliser curl.exe. La deuxième commande augmente le stock de deux unités. Une réponse de consultation peut prendre cette forme.

```json
{"etat":"succes","fiche":{"format":"EAN13","code":"0001234567895","designation":"Boîtier de commande","quantite":5},"operation":"consultation","source":"catalogue"}
```

Les erreurs utilisent le champ etat. Codes HTTP : 400 demande_invalide, 413 corps dépassant la limite du proxy, 422 code_illisible ou code_non_conforme, 404 produit_absent, 409 stock_insuffisant, 503 service_indisponible, 504 mouvement_non_confirme. Après une réponse incertaine, vérifier le stock avant toute nouvelle tentative. Aucun mouvement n’est rejoué automatiquement.

Swagger UI est disponible sur /swagger dans le réseau metier. Pour lire le contrat OpenAPI depuis l’ambassadeur sans exposer de port supplémentaire :

```sh
docker compose exec ambassadeur python -c "import httpx;print(httpx.get('http://datawarehouse:8080/swagger/v1/swagger.json').text)"
```

## Validation

Le [parcours de recette manuelle](tests/RECETTE.md) contient les données à saisir, les résultats attendus et les vérifications de persistance.

- Lancer les tests unitaires avec `./test.ps1` sous PowerShell ou `sh test.sh` sous Linux. Docker installe les dépendances des services. Les tests simulent le stockage et les appels interservices. Le décodage des images et de leurs variantes inclinées est réel.
- Recette complète avec Python 3.10+ sur l’hôte et le port 8080 libre : `python tests/integration.py`. Le script crée un projet Compose temporaire de nom aléatoire. Il vérifie les lectures, le cache, les écritures concurrentes, les pannes Redis et PostgreSQL, la persistance, Swagger et l’isolation. Il supprime uniquement les volumes de cette pile temporaire.
- Tests locaux séparés : `node --test web/stock.test.js`, `dotnet run --project tests/StockTests` et `python tests/test_services.py` après installation des deux requirements.txt et de libzbar. Dans web, `npm ci`, `npm run lint` et `npm run build` permettent de contrôler le front.
- Le dépôt Git inclut un workflow de vérification sur runner Ubuntu. Les commandes locales restent utilisables depuis l’archive.

## Limites

Une seule instance de Data Access coordonne les lectures et mouvements via 128 verrous. Une erreur Redis change la génération locale des clés concernées. Les anciennes fiches deviennent inaccessibles puis expirent. Les changements directs en base contournent ce mécanisme. Plusieurs répliques exigeraient une coordination distribuée. Les codes QR textuels doivent être en UTF-8 non vide, sans octet nul et de 2 953 octets maximum. Le stock utilise un entier PostgreSQL signé de 32 bits. Le catalogue est préchargé et aucune fiche n’est créée à la demande.
