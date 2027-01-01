"""F3 : identification par image ou saisie, sans accès au catalogue."""
import os

os.environ.setdefault("OPENCV_IO_MAX_IMAGE_PIXELS", "24000000")
import cv2 as cv
import numpy as np
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import JSONResponse
from pyzbar.pyzbar import decode

app = FastAPI(title="Identification QR et EAN-13")
LIMIT = 5 * 1024 * 1024
FORMATS = {"QRCODE": "QR", "EAN13": "EAN13"}


def reject(state):
    return JSONResponse({"etat": state}, status_code=400 if state == "demande_invalide" else 422)


def valid(kind, code):
    if not code or "\0" in code:
        return False
    if kind == "QR":
        return len(code.encode("utf-8")) <= 2953
    if kind != "EAN13" or len(code) != 13 or not code.isascii() or not code.isdigit():
        return False
    return sum(int(digit) * (1 if i % 2 == 0 else 3)
               for i, digit in enumerate(code)) % 10 == 0


def identify(content):
    if not content.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ValueError
    try:
        image = cv.imdecode(np.frombuffer(content, np.uint8), cv.IMREAD_GRAYSCALE)
    except cv.error as exc:
        raise ValueError from exc
    if image is None:
        raise ValueError
    results = [(FORMATS.get(item.type), item.data) for item in decode(image)]
    # ZBar peut réinterpréter un QR UTF-8 sans indicateur de jeu de caractères.
    # Préférer les octets du QR et ne jamais choisir arbitrairement parmi plusieurs codes.
    if not results or (len(results) == 1 and results[0][0] == "QR"):
        reader = cv.QRCodeDetector()
        try:
            if hasattr(reader, "detectAndDecodeBytesMulti"):
                _, codes, _, _ = reader.detectAndDecodeBytesMulti(image)
            else:
                _, texts, _, _ = reader.detectAndDecodeMulti(image)
                codes = [text.encode("utf-8") for text in texts]
            qr_codes = [("QR", value) for value in codes if value]
            if qr_codes:
                results = qr_codes
        except cv.error:
            pass
    # OpenCV récupère notamment les photos de codes-barres inclinés.
    try:
        _, values, kinds, _ = cv.barcode_BarcodeDetector().detectAndDecodeWithType(image)
        extras = [(kind.replace("_", ""), value.encode()) for kind, value in zip(kinds, values) if value]
        for item in results:
            if item in extras:
                extras.remove(item)
        results.extend(extras)
    except cv.error:
        pass
    return results


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/decode")
def process(file: UploadFile | None = File(None), format: str | None = Form(None),
            code: str | None = Form(None)):
    if file is not None:
        if format is not None or code is not None:
            return reject("demande_invalide")
        content = file.file.read(LIMIT + 1)
        if len(content) > LIMIT:
            return reject("demande_invalide")
        try:
            results = identify(content)
        except UnicodeDecodeError:
            return reject("code_non_conforme")
        except ValueError:
            return reject("demande_invalide")
        if len(results) != 1:
            return reject("code_illisible")
        format, raw = results[0]
        try:
            code = raw.decode("utf-8")
        except UnicodeDecodeError:
            return reject("code_non_conforme")
    elif not format or code is None:
        return reject("demande_invalide")
    if not valid(format, code):
        return reject("code_non_conforme")
    return {"etat": "succes", "format": format, "code": code}
