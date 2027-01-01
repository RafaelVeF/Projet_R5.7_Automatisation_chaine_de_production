# Recette manuelle de Repère

Exécuter les commandes depuis le dossier contenant docker-compose.yml. Commencer par le test automatisé si le port 8080 est libre. Les deux procédures utilisent des projets Compose distincts.

## 1. Recette automatique

```powershell
python projet.py test
```

Le script requiert Python 3.10+ et Docker Compose. Il lance les trois suites unitaires puis crée et supprime une pile temporaire pour les tests d’intégration. Vérifier le bilan « 4/4 suites réussies » et le code de sortie `$LASTEXITCODE` égal à 0. Les détails sont dans `logs/python.log`, `logs/web.log`, `logs/dotnet.log` et `logs/integration.log`.

Pour exécuter les contrôles unitaires indépendamment de la recette, lancer `.\test.ps1` ou `sh test.sh`. Le catalogue et le cache y sont simulés. Les tests de données incertaines et d'échec d'invalidation sont déterministes dans cette suite.

## 2. Lancement pour les essais manuels

```powershell
python projet.py start
```

Ouvrir http://localhost:8080, puis suivre le tableau ci-dessous. Le stock existant est conservé. Pour cette méthode, omettre `-p $projet` dans les commandes des sections 3 et 4. La commande `docker compose down` arrête la démonstration.

### Variante facultative sur une base neuve

Laisser 8080 libre. Si une pile du projet tourne déjà, l'arrêter depuis son dossier avec `docker compose stop`, puis la relancer après les essais avec `docker compose start`. Garder la même fenêtre PowerShell pour conserver la variable $projet.

```powershell
$projet = "demo-" + (Get-Date -Format yyyyMMddHHmmss)
docker compose -p $projet up --build -d --wait
docker compose -p $projet ps
```

Les six services doivent être actifs. Seul web publie un port, 127.0.0.1:8080 vers le port 80. Un port affiché sans flèche dans la colonne PORTS peut être un port interne. Ouvrir http://localhost:8080 et effectuer les étapes dans l'ordre. « Réinitialiser » vide le formulaire et laisse le stock intact.

| Étape | Action | Résultat attendu |
|---|---|---|
| 1 | Consulter EAN-13 `0001234567895` | Boîtier de commande, 5 unités, zéros visibles |
| 2 | Importer examples/EAN13.png puis consulter | Même fiche et même quantité |
| 3 | Consulter EAN-13 `0001234567896` | Code non conforme |
| 4 | Consulter QR `INCONNU-42` deux fois | Produit absent les deux fois |
| 5 | Importer examples/ART-001.png | Capteur de proximité inductif, 25 unités |
| 6 | Saisir QR `ART-001` et ajouter un espace à la fin | Capteur de proximité étanche, 6 unités |
| 7 | Consulter le QR `art-001` en minuscules | Produit absent |
| 8 | Importer séparément examples/sans-code.png et examples/deux-codes.png, demander une sortie de 1 | Code illisible dans les deux cas. ART-001 reste à 25 et ART-002 à 10 |
| 9 | Entrée de 0, de -1 puis de 1.5 sur le boîtier | Refus des trois quantités. Consulter pour vérifier que le stock reste à 5 |
| 10 | Sortie de 8 sur le boîtier | Stock insuffisant. Il reste 5 |
| 11 | Consulter QR `0001234567895`, même texte que l'EAN | Étiquette de contrôle QR à 0 |
| 12 | Entrée de 3 sur cette fiche QR et consultation immédiate | Confirmation, puis 3 unités. Le boîtier EAN reste à 5 |
| 13 | Sortie de 4 sur le boîtier EAN, puis nouvelle consultation | Confirmation et 1 unité. La seconde sortie de 4 est refusée |
| 14 | Importer un JPEG ou PNG de plus de 5 Mio | Refus du fichier avant mouvement |
| 15 | Importer une image WebP renommée en .png | Demande invalide. C’est le cas de l’original à la racine du dépôt Git |
| 16 | Importer `examples/qr-code.png` | Badge de contrôle, 12 unités. L’URL du QR reste du texte |
| 17 | Importer `examples/code-barre-test.png` | Boîte de vis M6, EAN-13 `8412345678905`, 20 unités |
| 18 | Photographier chaque code des étapes 16 et 17 avec une inclinaison de 15° environ. Garder les marges blanches, importer les JPEG un par un | Même code, même fiche et même quantité que sur l’original |

La photo `20260924_153249.jpg` à la racine du dépôt donne l’EAN-13 `4002911811894` du consommable de production, initialement à 18 unités. Cette photo ne fait pas partie du ZIP.

## 3. Persistance et cache

```powershell
docker compose -p $projet down
docker compose -p $projet up -d --wait
```

Actualiser le navigateur. Le boîtier EAN doit toujours avoir 1 unité et la fiche QR numérique 3. Pour observer le cache, exécuter ces commandes après le redémarrage sans consulter ART-002 dans le navigateur.

```powershell
$requete = @{ operation = "consultation"; format = "QR"; code = "ART-002" }
$url = "http://localhost:8080/api/scan"
(Invoke-RestMethod -Uri $url -Method Post -Body $requete).source
(Invoke-RestMethod -Uri $url -Method Post -Body $requete).source
Start-Sleep -Seconds 62
(Invoke-RestMethod -Uri $url -Method Post -Body $requete).source
```

Les réponses successives doivent donner catalogue, cache, catalogue. Le délai teste réellement l’expiration de 60 secondes.

## 4. Scénarios de panne et fin de démonstration

- La recette automatique lance deux sorties simultanées de 4 sur une fiche à 5. Elle exige un succès, un refus HTTP 409 et un stock de 1. Deux clics successifs ne valident pas la concurrence.
- Le script arrête Redis puis vérifie la lecture et une entrée via PostgreSQL. Il arrête ensuite PostgreSQL et demande une fiche hors cache. HTTP 503 est attendu.
- Une écriture sans confirmation est différente d'un refus. Les tests unitaires simulent la perte de réponse. Dans l'application, consulter avant de réessayer pour éviter une double écriture.

En cas d'erreur, noter la saisie et le message observé puis relever les journaux avant de fermer la pile.

```powershell
docker compose -p $projet logs --tail 60
docker compose -p $projet down
```

Les volumes de démonstration sont conservés. Réutiliser la même valeur de $projet pour reprendre les tests sur ce stock.
