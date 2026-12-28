"""HTTP integration checks for fixture inference and reference metrics."""
import base64
from importlib import import_module
import os
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

SAMPLES = Path(__file__).resolve().parents[2] / "frontend" / "public"


class ServingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = patch.dict(os.environ, {
            "FIXTURE_MODE": "true",
            "RESTORATION_TOKEN": "restorer-test",
            "COMPARISON_TOKEN": "comparison-test",
        })
        cls.env.start()
        cls.addClassCleanup(cls.env.stop)
        cls.module = import_module("ai.serving.app")
        cls.client = cls.enterClassContext(TestClient(cls.module.app))
        owner = str(uuid4())
        cls.restore_headers = {"Authorization": "Bearer restorer-test", "X-Owner-ID": owner}
        cls.compare_headers = {"Authorization": "Bearer comparison-test", "X-Owner-ID": owner}

    @staticmethod
    def sample(name):
        return base64.b64encode((SAMPLES / f"sample-{name}.png").read_bytes()).decode()

    def infer(self, model, image, headers=None):
        body = {key: model[key] for key in ("modelId", "modelVersion", "checkpointSha256", "preprocessingVersion")}
        return self.client.post("/internal/v1/infer", headers=headers or self.restore_headers,
                                json={**body, "jobId": str(uuid4()), "imagePngBase64": image})

    def test_fixture_round_trip_and_infinite_psnr(self):
        catalog = self.client.get("/internal/v1/models", headers=self.restore_headers).json()["items"]
        self.assertEqual({model["modelId"] for model in catalog}, {"gaussian", "autoencoder", "dncnn", "unet"})
        outputs = []
        for model in catalog:
            self.assertTrue(model["available"])
            self.assertIn("-fixture-", model["modelVersion"])
            response = self.infer(model, self.sample("noisy"))
            self.assertEqual(response.status_code, 200, response.text)
            outputs.append(response.json())
        canonical = outputs[0]["canonicalInputPngBase64"]
        self.assertTrue(all(output["canonicalInputPngBase64"] == canonical for output in outputs))
        self.assertEqual(len({output["restoredPngBase64"] for output in outputs}), 4)
        restorations = [{"restorationId": str(uuid4()), "restoredPngBase64": output["restoredPngBase64"]}
                        for output in outputs]
        body = dict(jobId=str(uuid4()), preprocessingVersion="gray64-v1", metricConfigVersion="metrics-v1",
                    referencePngBase64=canonical, canonicalInputPngBase64=canonical, restorations=restorations)
        response = self.client.post("/internal/v1/metrics", headers=self.compare_headers, json=body)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["noisyMetrics"], {"mse": 0, "ssim": 1, "psnrDb": None, "psnrInfinite": True})
        self.assertEqual(len(response.json()["items"]), 2)

    def test_service_roles_and_model_pin(self):
        self.assertEqual(self.client.get("/internal/v1/models", headers=self.compare_headers).status_code, 401)
        model = self.client.get("/internal/v1/models", headers=self.restore_headers).json()["items"][0]
        model["checkpointSha256"] = "f" * 64
        response = self.infer(model, self.sample("noisy"))
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["code"], "MODEL_MISMATCH")
        self.assertEqual(response.json()["correlationId"], response.headers["X-Correlation-ID"])

    def test_missing_bundles_stay_unavailable(self):
        with patch.object(self.module, "FIXTURE", False), patch.object(self.module, "MODEL_DIR", Path("missing-models")):
            models, engines = self.module.registry()
        self.assertEqual(set(engines), {"gaussian"})
        self.assertTrue(models["gaussian"]["available"])
        self.assertTrue(all(not models[name]["available"] for name in ("autoencoder", "dncnn", "unet")))


if __name__ == "__main__":
    unittest.main()
