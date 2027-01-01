"""F2 et F5 : qualification, appels internes et restitution des résultats."""
import logging
import os
import re

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile as FormFile
from starlette.exceptions import HTTPException

app = FastAPI(title="Stock — Ambassadeur")
logger = logging.getLogger("uvicorn.error")
VISION = os.getenv("POST_TRAITEMENT_URL", "http://localhost:8002")
STOCK = os.getenv("DATAWAREHOUSE_URL", "http://localhost:8081")
LIMIT = 5 * 1024 * 1024
STATES = {"demande_invalide": 400, "code_illisible": 422, "code_non_conforme": 422,
          "produit_absent": 404, "stock_insuffisant": 409, "service_indisponible": 503,
          "mouvement_non_confirme": 504}


def error(state="demande_invalide"):
    return JSONResponse({"etat": state}, status_code=STATES[state])


def qualify(form):
    if any(len(form.getlist(key)) != 1 for key in form):
        return None
    if set(form) - {"operation", "quantite", "code", "format", "file"}:
        return None
    if any(not isinstance(value, str) for key, value in form.items() if key != "file"):
        return None
    operation = form.get("operation")
    quantity = form.get("quantite", "")
    if operation == "consultation" and "quantite" not in form:
        return {"operation": operation}
    if operation in ("entree", "sortie") and re.fullmatch(r"[0-9]{1,10}", quantity):
        if 0 < int(quantity) <= 2147483647:
            return {"operation": operation, "quantite": int(quantity)}
    return None


def valid_product(product, params):
    if not isinstance(product, dict):
        return False
    if product.get("format") != params["format"] or product.get("code") != params["code"]:
        return False
    quantity = product.get("quantite")
    return isinstance(product.get("designation"), str) and type(quantity) is int and quantity >= 0


async def forward(params, payload):
    uncertain = False
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(12, connect=3)) as client:
            response = await client.post(f"{VISION}/api/decode", **payload)
            data = response.json()
            if response.status_code != 200:
                state = data.get("etat")
                if state in ("code_illisible", "code_non_conforme", "demande_invalide"):
                    return error(state)
                return error("service_indisponible")
            if (data.get("etat") != "succes" or data.get("format") not in ("QR", "EAN13")
                    or not isinstance(data.get("code"), str) or not data["code"]):
                return error("service_indisponible")
            if "data" in payload and any(data[key] != value for key, value in payload["data"].items()):
                # Une réponse incohérente ne doit jamais déplacer le stock d'un autre article.
                return error("service_indisponible")
            params.update(format=data["format"], code=data["code"])
            uncertain = params["operation"] != "consultation"
            response = await client.post(f"{STOCK}/api/stocks", json=params)
            result = response.json()
            state = result.get("etat")
            if state in STATES and STATES[state] == response.status_code:
                return error(state)
            product = result.get("fiche")
            if response.status_code == 200 and state == "succes" and valid_product(product, params):
                return {"etat": state, "fiche": product, "operation": params["operation"],
                        "source": result.get("source")}
    except (httpx.ConnectError, httpx.ConnectTimeout):
        uncertain = False
    except (httpx.RequestError, ValueError, AttributeError, TypeError):
        logger.warning("Réponse interne absente ou invalide")
    return error("mouvement_non_confirme" if uncertain else "service_indisponible")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/scan")
async def scan(request: Request):
    try:
        async with request.form(max_files=1, max_fields=5) as form:
            params = qualify(form)
            if not params:
                return error()
            if "file" in form:
                file = form["file"]
                if not isinstance(file, FormFile) or "format" in form or "code" in form:
                    return error()
                content = await file.read(LIMIT + 1)
                if len(content) > LIMIT or not content.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
                    return error()
                payload = {"files": {"file": ("image", content, "application/octet-stream")}}
            elif form.get("format") and "code" in form:
                if form["code"] == "":
                    return error("code_non_conforme")
                payload = {"data": {"format": form["format"], "code": form["code"]}}
            else:
                return error()
        return await forward(params, payload)
    except HTTPException:
        return error()
