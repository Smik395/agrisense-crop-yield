import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from fastapi.testclient import TestClient
from backend.database import generate_and_seed_data
from ml.random_forest_model import train_and_save_model
from ml.leaf_diagnosis import ensure_sample_leaves
from backend.main import app


def run_tests():
    generate_and_seed_data()
    rf = train_and_save_model()
    ensure_sample_leaves()
    print("RF Metrics:", rf.metrics_)
    assert rf.metrics_["train_records"] == 1280
    assert rf.metrics_["test_records"] == 320
    assert rf.metrics_["r2_score"] > 0.65

    with TestClient(app) as client:
        # Clean signup without location
        r = client.post("/api/auth/signup", json={
            "full_name": "Suman Das",
            "username": "suman_test_user",
            "password": "pass1234",
        })
        if r.status_code == 200:
            token = r.json()["token"]
        else:
            r = client.post("/api/auth/login", json={"username": "suman_test_user", "password": "pass1234"})
            assert r.status_code == 200
            token = r.json()["token"]

        headers = {"X-Auth-Token": token}
        r = client.get("/api/auth/me", headers=headers)
        assert r.status_code == 200

        # Static + dynamic zones for any city in the world
        r = client.get("/api/zones", params={"country": "India", "state": "West Bengal", "city": "Howrah"})
        assert r.status_code == 200 and len(r.json()["zones"]) == 3

        r = client.get("/api/zones", params={"country": "Japan", "state": "Kanto", "city": "Tsukuba"})
        assert r.status_code == 200 and len(r.json()["zones"]) == 3

        r = client.post("/api/predict-yield", headers=headers, json={
            "country": "India",
            "state": "West Bengal",
            "city": "Howrah",
            "zone_name": "Uluberia Lower Gangetic Alluvial Block",
            "crop": "Rice",
            "season": "Kharif (Summer/Monsoon)",
            "area_ha": 2.5,
            "nitrogen": 55.0,
            "phosphorus": 30.0,
            "potassium": 28.0,
            "temperature": 27.5,
            "rainfall": 1480.0,
            "soil_ph": 6.4,
            "subsidy_inr": 2500.0,
        })
        assert r.status_code == 200
        pred = r.json()
        print("Real Zone Yield:", pred["baseline"]["yield_q_ha"], "-> Boosted:", pred["with_subsidy"]["yield_q_ha"])
        assert pred["with_subsidy"]["yield_q_ha"] >= pred["baseline"]["yield_q_ha"]

        with open("data/sample_leaves/sample_nitrogen_deficient.png", "rb") as f:
            r = client.post("/api/diagnose-leaf", headers=headers, data={"crop_species": "Ash Gourd"}, files={"file": ("leaf.png", f, "image/png")})
            assert r.status_code == 200
            print("Uploaded Leaf Diagnosis:", r.json()["predicted_class"], r.json()["confidence_pct"])
        with open("data/sample_leaves/sample_nitrogen_deficient.png", "rb") as f:
            r = client.post("/api/diagnose-leaf", headers=headers, data={"crop_species": "Rice", "growth_stage": "Maturity / Ripening"}, files={"file": ("ripe_rice.png", f, "image/png")})
            assert r.status_code == 200
            assert r.json()["predicted_class"] == "Normal Ripening (Harvest Stage)"
            assert r.json()["estimated_yield_loss_pct"] == 0.0
            print("Ripe Rice Diagnosis:", r.json()["predicted_class"], "loss:", r.json()["estimated_yield_loss_pct"])

    print("ALL TESTS PASSED!")


if __name__ == "__main__":
    run_tests()
