"""Deux commandes depuis monorepo-stock : python projet.py test | start."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parent
LOGS = ROOT / "logs"
URL = "http://127.0.0.1:8080"


def run(name, *args):
    log = LOGS / (name + ".log")
    with log.open("wb") as stream:
        result = subprocess.run(args, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT,
                                env={**os.environ, "PYTHONIOENCODING": "utf-8", "NO_COLOR": "1"})
    output = log.read_text(encoding="utf-8", errors="replace")
    if result.returncode:
        print(f"ÉCHEC  |  logs/{log.name}")
        print("\n".join(output.strip().splitlines()[-8:]))
    return result.returncode == 0, output


def count_checks(name, output):
    if name == "python":
        match = re.search(r"Ran (\d+) tests? in ", output)
    elif name == "web":
        match = re.search(r"\bpass (\d+)\b", output)
    else:
        return len(re.findall(r"(?m)^(?:#\d+\s+[\d.]+\s+)?OK ", output))
    return int(match[1]) if match else None


def test():
    identifier = uuid.uuid4().hex
    results = []
    suites = [
        ("python", "Python / API et images"),
        ("web", "JavaScript / formulaire"),
        ("dotnet", "C# / stock et cache"),
        ("integration", "Docker / recette complète"),
    ]
    for index, (name, label) in enumerate(suites, 1):
        print(f"[{index}/4] {label} ... ", end="", flush=True)
        if name == "integration":
            args = [sys.executable, "-u", "tests/integration.py"]
        else:
            args = ["docker", "build", "--progress=plain", "-f", "tests/Dockerfile",
                    "--target", name + "-tests", "--build-arg", "TEST_RUN=" + identifier, "."]
        passed, output = run(name, *args)
        count = count_checks(name, output)
        if passed:
            print("OK" + (f" ({count} contrôles)" if count else ""))
        results.append((label, passed, count))

    success = sum(passed for _, passed, _ in results)
    print(f"\nBILAN   {success}/{len(results)} suites réussies")
    for label, passed, count in results:
        status = "OK" if passed else "ÉCHEC"
        detail = f"  {count} contrôles" if passed and count else ""
        print(f"{label:<28} {status}{detail}")
    if all(ok and n for _, ok, n in results):
        print(f"Total   {sum(n for _, _, n in results)} contrôles réussis")
    print("Journaux complets dans logs/")
    return 0 if success == len(results) else 1


def start():
    print("Construction et démarrage des six services ...", flush=True)
    ok, _ = run("deploiement", "docker", "compose", "up", "--build", "-d",
                "--wait", "--wait-timeout", "180")
    if not ok:
        return 1
    # Sur un volume déjà initialisé, PostgreSQL ne rejoue pas init.sql.
    # Ajouter seulement les références manquantes depuis le conteneur postgres.
    ok, _ = run("catalogue", "docker", "compose", "exec", "-T", "postgres", "sh", "-c",
                'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -f /opt/catalogue.sql')
    if not ok:
        return 1
    ok, status = run("conteneurs", "docker", "compose", "ps")
    if not ok:
        return 1
    print(status)
    # Vérifier le chemin complet avec une consultation, sans modifier le stock.
    for attempt in range(3):
        try:
            with urllib.request.urlopen(URL, timeout=5) as response:
                if response.status != 200:
                    raise ValueError("Interface inaccessible")
            body = b"operation=consultation&format=EAN13&code=0001234567895"
            with urllib.request.urlopen(URL + "/api/scan", body, timeout=25) as response:
                result = json.load(response)
            if result["etat"] != "succes" or result["fiche"]["code"] != "0001234567895":
                raise ValueError("Fiche de démonstration introuvable")
            print("Interface et consultation OK  |  http://localhost:8080")
            print("Arrêt sans effacer le stock  |  docker compose down")
            return 0
        except (OSError, KeyError, TypeError, ValueError) as error:
            if attempt == 2:
                print(f"Services démarrés mais consultation impossible ({error}).")
                print("Diagnostic dans logs/services.log")
                run("services", "docker", "compose", "logs", "--tail", "60")
                return 1
            time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commande", choices=["test", "start"])
    command = parser.parse_args().commande
    LOGS.mkdir(exist_ok=True)
    if not run("docker", "docker", "info", "--format", "{{.ServerVersion}}")[0]:
        print("Moteur Docker inaccessible. Aucune opération lancée.")
        return 1
    if not run("compose", "docker", "compose", "config", "--quiet")[0]:
        return 1
    return test() if command == "test" else start()


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as error:
        print(f"Impossible d’exécuter la commande ({error}).")
        sys.exit(1)
