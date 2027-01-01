import importlib.util
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import httpx
import numpy as np
from fastapi.testclient import TestClient


def service(name):
    path = Path(__file__).resolve().parents[1] / name / "main.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gateway = service("ambassadeur")
vision = service("post-traitement")
api = TestClient(gateway.app)
decoder = TestClient(vision.app)
sample = {"format": "EAN13", "code": "0001234567895"}
lookup = {**sample, "operation": "consultation"}
EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
PRODUCTS = [
    ("ART-001", "QR", "ART-001"),
    ("EAN13", "EAN13", sample["code"]),
    ("qr-code", "QR", "https://idemia-mobile-id.com/testqr-success"),
    ("code-barre-test", "EAN13", "8412345678905"),
]


def qr(text):
    matrix = cv.QRCodeEncoder_create().encode(text)
    return cv.resize(np.pad(matrix, 6, constant_values=255), None, fx=8, fy=8,
                     interpolation=cv.INTER_NEAREST)


def png(image):
    return cv.imencode(".png", image)[1].tobytes()


def scan(content):
    return decoder.post("/api/decode", files={"file": ("test.png", content)})


class VisionTests(unittest.TestCase):
    def test_examples(self):
        for name, kind, value in PRODUCTS:
            data = (EXAMPLES / (name + ".png")).read_bytes()
            self.assertEqual(scan(data).json(), {"etat": "succes", "format": kind, "code": value})

    def test_inclined_jpeg(self):
        for name, kind, code in PRODUCTS:
            image = cv.imread(str(EXAMPLES / (name + ".png")), cv.IMREAD_GRAYSCALE)
            h, w = image.shape
            for angle in [-15, 12, 25]:
                with self.subTest(name=name, angle=angle):
                    rotation = cv.getRotationMatrix2D((w / 2, h / 2), angle, 0.77)
                    tilted = cv.warpAffine(image, rotation, (w, h), borderValue=255)
                    jpeg = cv.imencode(".jpg", tilted, [cv.IMWRITE_JPEG_QUALITY, 87])[1]
                    self.assertEqual(scan(jpeg.tobytes()).json(),
                                     {"etat": "succes", "format": kind, "code": code})

    def test_qr_perspective(self):
        image = qr("ART-001")
        h, w = image.shape
        corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        projected = np.float32([[30, 8], [w-10, 25], [w-30, h-5], [5, h-30]])
        matrix = cv.getPerspectiveTransform(corners, projected)
        photo = cv.warpPerspective(image, matrix, (w, h), borderValue=255)
        self.assertEqual(scan(png(photo)).json()["code"], "ART-001")

    def test_second_attempt(self):
        with patch.object(vision, "read_codes", side_effect=[[], [("QR", b"ART-001")]]) as reader:
            self.assertEqual(scan(png(qr("ART-001"))).json()["code"], "ART-001")
            self.assertEqual(reader.call_count, 2)

    def test_ean(self):
        self.assertEqual(decoder.post("/api/decode", data=sample).json()["code"], sample["code"])
        for bad in ["0001234567896", "123", "０001234567895", "5901234123457 "]:
            self.assertFalse(vision.valid("EAN13", bad))

    def test_qr(self):
        self.assertTrue(vision.valid("QR", "Étiquette "))
        self.assertFalse(vision.valid("QR", ""))
        self.assertFalse(vision.valid("AZTEC", "abc"))
        self.assertEqual(scan(png(qr("ART-001 "))).json()["code"], "ART-001 ")

    def test_zero_or_two(self):
        for image in [np.full((200, 200), 255, np.uint8), np.hstack([qr("A"), qr("B")])]:
            self.assertEqual(scan(png(image)).json()["etat"], "code_illisible")

    def test_utf8_exact(self):
        for value in ["café", "Étui été 🚀", "東京", "ART-001 "]:
            with self.subTest(value=value):
                self.assertEqual(scan(png(qr(value))).json()["code"], value)

    def test_invalid_fixtures(self):
        for filename in ["sans-code.png", "deux-codes.png"]:
            raw = (EXAMPLES / filename).read_bytes()
            self.assertEqual(scan(raw).json(), {"etat": "code_illisible"})

    def test_invalid_images(self):
        for content in [b"RIFFfakeWEBP", b"\x89PNG\r\n\x1a\n", b"a" * (vision.LIMIT + 1)]:
            self.assertEqual(scan(content).status_code, 400)

    def test_invalid_utf8(self):
        with patch.object(vision, "identify", return_value=[("QR", b"\xff")]):
            self.assertEqual(scan(b"x").json()["etat"], "code_non_conforme")


class GatewayTests(unittest.TestCase):
    def test_reject_before_network(self):
        for data in [{}, {**lookup, "quantite": "1"}, {**lookup, "operation": "delete"},
                     *[{**lookup, "operation": "sortie", "quantite": q}
                       for q in ["0", "-1", "3.5", "abc", "2147483648"]]]:
            self.assertEqual(api.post("/api/scan", data=data).status_code, 400)

    def test_wrong_file(self):
        for raw in [b"RIFFwebp", b"\xff\xd8\xff" + bytes(gateway.LIMIT)]:
            self.assertEqual(api.post("/api/scan", data={"operation": "consultation"},
                                      files={"file": ("x.jpg", raw)}).status_code, 400)

    def test_no_catalogue_on_invalid_ean(self):
        with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(
                422, json={"etat": "code_non_conforme"})) as call:
            self.assertEqual(api.post("/api/scan", data={**lookup, "code": "0001234567896"}).status_code, 422)
            self.assertEqual(call.await_count, 1)

    def test_movement(self):
        answers = [httpx.Response(200, json={"etat": "succes", **sample}),
                   httpx.Response(200, json={"etat": "succes", "fiche": {
                       **sample, "designation": "Test", "quantite": 7}})]
        with patch.object(httpx.AsyncClient, "post", side_effect=answers) as call:
            result = api.post("/api/scan", data={**lookup, "operation": "entree", "quantite": "2"})
            self.assertEqual(result.json()["fiche"]["quantite"], 7)
            self.assertEqual(call.await_args.kwargs["json"]["quantite"], 2)

    def test_inconsistent_key_never_reaches_stock(self):
        different = {"etat": "succes", "format": "QR", "code": "ART-002"}
        with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(200, json=different)) as call:
            fields = {**lookup, "operation": "sortie", "quantite": "1"}
            self.assertEqual(api.post("/api/scan", data=fields).status_code, 503)
            self.assertEqual(call.await_count, 1)

    def test_reject_ambiguous_request(self):
        with patch.object(httpx.AsyncClient, "post") as call:
            result = api.post("/api/scan", data=lookup, files={"file": ("code.png", png(qr("A")))})
            self.assertEqual(result.status_code, 400)
            self.assertEqual(call.await_count, 0)

    def test_uncertain(self):
        for op, status in [("entree", 504), ("consultation", 503)]:
            answers = [httpx.Response(200, json={"etat": "succes", **sample}), httpx.ReadTimeout("test")]
            with patch.object(httpx.AsyncClient, "post", side_effect=answers) as call:
                data = lookup if op == "consultation" else {**lookup, "operation": op, "quantite": "1"}
                self.assertEqual(api.post("/api/scan", data=data).status_code, status)
                self.assertEqual(call.await_count, 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
