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


def read_qr(image):
    # ZBar peut réinterpréter certains accents. Préférer les octets du QR.
    reader = cv.QRCodeDetector()
    if hasattr(reader, "detectAndDecodeBytesMulti"):
        _, values, _, _ = reader.detectAndDecodeBytesMulti(image)
    else:
        _, texts, _, _ = reader.detectAndDecodeMulti(image)
        values = [text.encode("utf-8") for text in texts]
    return [("QR", value) for value in values if value]


def read_codes(image):
    symbols = decode(image)
    results = [(FORMATS.get(item.type), item.data) for item in symbols]
    if len(results) > 1:
        return results

    try:
        qr = read_qr(image)
        if qr:
            if results and results[0][0] != "QR":
                return results + qr
            results = qr
    except cv.error:
        pass

    # OpenCV lit mieux les photos de codes-barres inclinés.
    try:
        _, values, kinds, boxes = cv.barcode_BarcodeDetector().detectAndDecodeWithType(image)
    except cv.error:
        return results

    for i, (kind, value) in enumerate(zip(kinds, values)):
        if not value:
            continue
        # Un EAN-13 avec zéro initial peut être renvoyé en UPC-A (12 chiffres).
        if kind == "UPC_A":
            kind, value = "EAN_13", "0" + value
        barcode = (kind.replace("_", ""), value.encode())
        if symbols and results[0][0] == barcode[0] == "EAN13":
            x, y, width, height = symbols[0].rect
            center = (x + width / 2, y + height / 2)
            if cv.pointPolygonTest(boxes[i], center, False) >= 0:
                # Même zone lue par les deux moteurs, compter le code une seule fois.
                results[0] = barcode
                symbols = []
                continue
        results.append(barcode)
    return results


def identify(content):
    if not content.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")):
        raise ValueError
    try:
        image = cv.imdecode(np.frombuffer(content, np.uint8), cv.IMREAD_GRAYSCALE)
    except cv.error as exc:
        raise ValueError from exc
    if image is None:
        raise ValueError

    results = read_codes(image)
    if results:
        return results

    # Deux essais supplémentaires uniquement en cas d'échec. La marge blanche
    # empêche de couper les coins pendant la rotation.
    scale = min(1, 1500 / max(image.shape))
    height, width = image.shape
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    small = cv.resize(image, size, interpolation=cv.INTER_AREA)
    h, w = small.shape
    size = int(np.hypot(w, h)) + 2
    for angle in (-20, 20):
        matrix = cv.getRotationMatrix2D((w / 2, h / 2), angle, 1)
        matrix[:, 2] += ((size - w) / 2, (size - h) / 2)
        rotated = cv.warpAffine(small, matrix, (size, size), borderValue=255)
        results = read_codes(rotated)
        if results:
            return results
    return []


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
