"""Tests sur une pile éphémère. Le port 8080 doit être libre."""
import concurrent.futures
import json
from pathlib import Path
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "recette-" + uuid.uuid4().hex[:12]
URL = "http://127.0.0.1:8080/api/scan"
EAN = "0001234567895"


def compose(*args, capture=False):
    return subprocess.run(["docker", "compose", "-p", PROJECT, *args], cwd=ROOT, check=True,
                          text=True, stdout=subprocess.PIPE if capture else None).stdout


def call(code=EAN, op="consultation", amount=None, kind="EAN13", image=False):
    fields = {"operation": op}
    headers = {}
    if amount is not None:
        fields["quantite"] = str(amount)
    if image:
        headers["Content-Type"] = "multipart/form-data; boundary=stocktest"
        body = (b'--stocktest\r\nContent-Disposition: form-data; name="operation"\r\n\r\nconsultation\r\n'
                b'--stocktest\r\nContent-Disposition: form-data; name="file"; filename="code.png"\r\n'
                b'Content-Type: image/png\r\n\r\n' + (ROOT / "examples/ART-001.png").read_bytes()
                + b'\r\n--stocktest--\r\n')
    else:
        body = urllib.parse.urlencode(dict(fields, format=kind, code=code)).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(URL, body, headers), timeout=35) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def check(valid, label):
    if not valid:
        raise RuntimeError(label)
    print("OK", label, flush=True)


def ready(quantity):
    for _ in range(25):
        try:
            status, data = call()
            if status == 200 and data["fiche"]["quantite"] == quantity:
                return
        except (OSError, ValueError):
            pass
        time.sleep(1)
    raise RuntimeError("Le stock attendu n'est pas accessible")


def verify():
    ready(5)
    check(call()[1]["fiche"]["code"] == EAN, "zéros initiaux")
    check(call()[1]["source"] == "cache", "lecture Redis")
    check(call("0001234567896")[0] == 422, "clé EAN invalide")
    check(call("inconnu", kind="QR")[0] == 404, "produit absent")
    check(call("ART-001 ", kind="QR")[1]["fiche"]["quantite"] == 6, "espace QR final")
    check(call(image=True)[1]["fiche"]["quantite"] == 25, "PNG et décodage QR")
    check(call(EAN, "entree", 3, "QR")[1]["fiche"]["quantite"] == 3, "clé distincte et entrée")
    check(call(kind="QR")[1]["fiche"]["quantite"] == 3, "cache invalidé")
    check(call(EAN, "sortie", 8)[0] == 409 and call()[1]["fiche"]["quantite"] == 5, "refus sans effet")
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        statuses = sorted(pool.map(lambda _: call(EAN, "sortie", 4)[0], range(2)))
    check(statuses == [200, 409] and call()[1]["fiche"]["quantite"] == 1, "deux sorties concurrentes")
    compose("stop", "redis")
    time.sleep(1)
    check(call()[1]["source"] == "catalogue", "repli SQL sans Redis")
    check(call(EAN, "entree", 2)[1]["fiche"]["quantite"] == 3, "écriture sans Redis")
    compose("start", "redis")
    ready(3)
    compose("stop", "postgres")
    check(call("5901234123457")[0] == 503, "base indisponible sur clé absente du cache")
    compose("down")
    compose("up", "-d", "--wait", "--wait-timeout", "150")
    ready(3)
    check(True, "persistance après recréation des conteneurs")
    compose("exec", "-T", "ambassadeur", "python", "-c",
            "import httpx; httpx.get('http://datawarehouse:8080/swagger/v1/swagger.json').raise_for_status()")
    check(True, "Swagger interne")
    compose("exec", "-T", "web", "sh", "-ec", "! getent hosts postgres && ! getent hosts redis")
    check(True, "isolation du front")


if __name__ == "__main__":
    print("Projet de test", PROJECT)
    try:
        compose("up", "--build", "-d", "--wait", "--wait-timeout", "150")
        verify()
    except Exception:
        compose("logs", "--tail", "20")
        raise
    finally:
        # Seules les ressources créées pour cette exécution sont concernées.
        compose("down", "--volumes")
