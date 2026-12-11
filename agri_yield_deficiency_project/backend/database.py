import hashlib
import os
import secrets
import sqlite3
import numpy as np
import pandas as pd

from backend.locations import get_all_zones_flat

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "agri_system.db")
CSV_PATH = os.path.join(DATA_DIR, "agricultural_records.csv")


def get_connection():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _hash_password(password: str, salt: str = None):
    if salt is None:
        salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return dk.hex(), salt


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cols = [r["name"] for r in cur.execute("PRAGMA table_info(soil_records)").fetchall()]
    if cols and "zone_name" not in cols:
        cur.execute("DROP TABLE IF EXISTS soil_records")
        cur.execute("DROP TABLE IF EXISTS predictions_log")
        cur.execute("DROP TABLE IF EXISTS leaf_diagnoses")

    cur.execute("""
    CREATE TABLE IF NOT EXISTS farmers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        username TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        salt TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS farmer_sessions (
        token TEXT PRIMARY KEY,
        farmer_id INTEGER NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (farmer_id) REFERENCES farmers(id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS soil_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        country TEXT NOT NULL,
        state TEXT NOT NULL,
        city TEXT NOT NULL,
        zone_name TEXT NOT NULL,
        fertility_index REAL NOT NULL,
        crop TEXT NOT NULL,
        season TEXT NOT NULL,
        nitrogen REAL NOT NULL,
        phosphorus REAL NOT NULL,
        potassium REAL NOT NULL,
        temperature REAL NOT NULL,
        rainfall REAL NOT NULL,
        soil_ph REAL NOT NULL,
        area_ha REAL NOT NULL,
        yield_q_ha REAL NOT NULL,
        deficiency_score REAL NOT NULL,
        deficiency_label TEXT NOT NULL
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS predictions_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        farmer_id INTEGER,
        country TEXT NOT NULL,
        state TEXT NOT NULL,
        city TEXT NOT NULL,
        zone_name TEXT NOT NULL,
        crop TEXT NOT NULL,
        season TEXT NOT NULL,
        area_ha REAL NOT NULL,
        nitrogen REAL NOT NULL,
        phosphorus REAL NOT NULL,
        potassium REAL NOT NULL,
        temperature REAL NOT NULL,
        rainfall REAL NOT NULL,
        soil_ph REAL NOT NULL,
        subsidy_inr REAL NOT NULL,
        predicted_yield_q_ha REAL NOT NULL,
        boosted_yield_q_ha REAL NOT NULL,
        deficiency_risk_pct REAL NOT NULL,
        boosted_deficiency_pct REAL NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS leaf_diagnoses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        farmer_id INTEGER,
        image_name TEXT NOT NULL,
        crop_species TEXT NOT NULL,
        predicted_class TEXT NOT NULL,
        confidence REAL NOT NULL,
        green_ratio REAL NOT NULL,
        yellow_ratio REAL NOT NULL,
        brown_ratio REAL NOT NULL,
        estimated_yield_loss_pct REAL NOT NULL,
        recommendation TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS rag_knowledge_base (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        topic TEXT NOT NULL,
        crop TEXT NOT NULL,
        nutrient TEXT NOT NULL,
        symptoms TEXT NOT NULL,
        remedy TEXT NOT NULL,
        subsidy_scheme TEXT NOT NULL
    )
    """)

    conn.commit()
    conn.close()


def create_farmer(full_name: str, username: str, password: str):
    conn = get_connection()
    existing = conn.execute("SELECT id FROM farmers WHERE username = ?", (username.strip().lower(),)).fetchone()
    if existing:
        conn.close()
        return None
    pw_hash, salt = _hash_password(password)
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO farmers (full_name, username, password_hash, salt) VALUES (?, ?, ?, ?)",
        (full_name.strip(), username.strip().lower(), pw_hash, salt),
    )
    farmer_id = cur.lastrowid
    token = secrets.token_urlsafe(32)
    cur.execute("INSERT INTO farmer_sessions (token, farmer_id) VALUES (?, ?)", (token, farmer_id))
    conn.commit()
    farmer = dict(conn.execute("SELECT id, full_name, username FROM farmers WHERE id = ?", (farmer_id,)).fetchone())
    conn.close()
    return {"token": token, "farmer": farmer}


def authenticate_farmer(username: str, password: str):
    conn = get_connection()
    row = conn.execute("SELECT * FROM farmers WHERE username = ?", (username.strip().lower(),)).fetchone()
    if not row:
        conn.close()
        return None
    pw_hash, _ = _hash_password(password, row["salt"])
    if not secrets.compare_digest(pw_hash, row["password_hash"]):
        conn.close()
        return None
    token = secrets.token_urlsafe(32)
    conn.execute("INSERT INTO farmer_sessions (token, farmer_id) VALUES (?, ?)", (token, row["id"]))
    conn.commit()
    farmer = {"id": row["id"], "full_name": row["full_name"], "username": row["username"]}
    conn.close()
    return {"token": token, "farmer": farmer}


def get_farmer_by_token(token: str):
    if not token:
        return None
    conn = get_connection()
    row = conn.execute(
        """
        SELECT f.id, f.full_name, f.username
        FROM farmer_sessions s
        JOIN farmers f ON s.farmer_id = f.id
        WHERE s.token = ?
        """,
        (token,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def generate_and_seed_data(seed: int = 42):
    init_db()
    conn = get_connection()
    cur = conn.cursor()

    if cur.execute("SELECT COUNT(*) FROM farmers").fetchone()[0] == 0:
        conn.close()
        create_farmer("Ramesh Mondal", "farmer@demo", "demo1234")
        conn = get_connection()
        cur = conn.cursor()

    existing = cur.execute("SELECT COUNT(*) FROM soil_records").fetchone()[0]
    if existing >= 1000:
        conn.close()
        return

    rng = np.random.default_rng(seed)
    n_records = 1000
    zones = get_all_zones_flat()

    from ml.random_forest_model import CROP_OPTIMA
    all_crops = list(CROP_OPTIMA.keys())
    n_records = 1600
    rows = []
    for i in range(n_records):
        z = zones[i % len(zones)]
        zone_crops = z.get("suitable_crops") or all_crops
        crop = rng.choice(zone_crops) if rng.random() < 0.75 else rng.choice(all_crops)
        opt = CROP_OPTIMA[crop]
        base_yield = opt["base_yield"]
        opt_n, opt_p, opt_k = opt["N"], opt["P"], opt["K"]
        opt_temp, opt_rain, opt_ph = opt["temp"], opt["rain"], opt["ph"]
        if crop in ("Wheat", "Mustard", "Chickpea", "Potato"):
            season = "Rabi (Winter)"
        elif crop in ("Ash Gourd", "Tomato"):
            season = rng.choice(["Kharif (Summer/Monsoon)", "Zaid (Spring)"])
        else:
            season = rng.choice(["Kharif (Summer/Monsoon)", "Rabi (Winter)", "Zaid (Spring)"], p=[0.65, 0.20, 0.15])

        nitrogen = float(np.clip(rng.normal(z["n"] * 0.92, 24.0), 15.0, 180.0))
        phosphorus = float(np.clip(rng.normal(z["p"] * 0.92, 14.0), 10.0, 110.0))
        potassium = float(np.clip(rng.normal(z["k"] * 0.92, 15.0), 10.0, 120.0))
        temperature = float(np.clip(rng.normal(z["temp_c"], 3.2), 12.0, 40.0))
        rainfall = float(np.clip(rng.normal(z["rain_mm"], 180.0), 180.0, 2400.0))
        soil_ph = float(np.clip(rng.normal(z["ph"], 0.5), 4.5, 8.8))
        area_ha = float(np.round(rng.uniform(0.5, 8.0), 2))
        fertility_idx = float(z["fertility_index"])

        n_def = max(0.0, (opt_n - nitrogen) / opt_n)
        p_def = max(0.0, (opt_p - phosphorus) / opt_p)
        k_def = max(0.0, (opt_k - potassium) / opt_k)
        ph_stress = abs(soil_ph - opt_ph) / 2.5
        temp_stress = abs(temperature - opt_temp) / 15.0
        rain_stress = abs(rainfall - opt_rain) / (opt_rain + 250.0)

        deficiency_score = float(np.clip((0.45 * n_def + 0.25 * p_def + 0.30 * k_def) * 100.0 + ph_stress * 12.0, 2.0, 95.0))
        if deficiency_score < 22.0:
            deficiency_label = "Healthy"
        elif n_def >= k_def and n_def >= p_def:
            deficiency_label = "Nitrogen Deficient"
        elif k_def >= n_def and k_def >= p_def:
            deficiency_label = "Potassium Deficient"
        else:
            deficiency_label = "Phosphorus Deficient"

        n_gain = 14.0 * (1.0 - np.exp(-nitrogen / (opt_n * 0.65)))
        p_gain = 7.5 * (1.0 - np.exp(-phosphorus / (opt_p * 0.65)))
        k_gain = 7.5 * (1.0 - np.exp(-potassium / (opt_k * 0.65)))
        penalty = 11.0 * ph_stress + 9.0 * temp_stress + 10.0 * rain_stress
        zone_bonus = (fertility_idx - 1.0) * 28.0
        noise = rng.normal(0.0, 1.3)

        yield_q_ha = float(np.clip(base_yield - 14.0 + n_gain + p_gain + k_gain + zone_bonus - penalty + noise, 10.0, 75.0))

        rows.append((
            z["country"], z["state"], z["city"], z["zone_name"], fertility_idx,
            crop, season,
            round(nitrogen, 1), round(phosphorus, 1), round(potassium, 1),
            round(temperature, 1), round(rainfall, 1), round(soil_ph, 2),
            area_ha, round(yield_q_ha, 2), round(deficiency_score, 1), deficiency_label
        ))

    cur.executemany("""
    INSERT INTO soil_records (
        country, state, city, zone_name, fertility_index,
        crop, season, nitrogen, phosphorus, potassium,
        temperature, rainfall, soil_ph, area_ha, yield_q_ha, deficiency_score, deficiency_label
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, rows)

    df = pd.DataFrame(rows, columns=[
        "country", "state", "city", "zone_name", "fertility_index",
        "crop", "season", "nitrogen", "phosphorus", "potassium",
        "temperature", "rainfall", "soil_ph", "area_ha", "yield_q_ha", "deficiency_score", "deficiency_label"
    ])
    df.to_csv(CSV_PATH, index=False)

    if cur.execute("SELECT COUNT(*) FROM rag_knowledge_base").fetchone()[0] == 0:
        kb_rows = [
            (
                "Nitrogen Deficiency", "All Crops (Rice, Wheat, Ash Gourd, Maize)", "Nitrogen (N)",
                "Uniform pale-green to yellow chlorosis starting on older lower leaves; stunted vegetative growth and thin stems.",
                "Apply split doses of Urea (46% N) or Neem-Coated Urea (20-35 kg/ha top dressing) or organic compost/vermicompost. Verify soil N via Soil Health Card before basal application.",
                "Indian Gov Soil Health Card Scheme + Nutrient Based Subsidy (NBS) on Neem-Coated Urea."
            ),
            (
                "Potassium Deficiency", "Ash Gourd, Rice, Wheat", "Potassium (K)",
                "Yellowing and scorching (necrosis) along leaf margins and tips of older leaves; weak stalks and poor fruit/grain filling.",
                "Apply Muriate of Potash (MOP, 60% K2O) at 25-40 kg/ha or Sulphate of Potash (SOP) during flowering/fruiting stage; incorporate crop residue.",
                "Phosphatic & Potassic (P&K) Fertilizer Subsidy under NBS + State Micro-Nutrient Grants."
            ),
            (
                "Phosphorus Deficiency", "Wheat, Rice, Maize", "Phosphorus (P)",
                "Dark-green to purplish-red discoloration on older leaf undersides and stems; delayed root development and tillering.",
                "Apply Diammonium Phosphate (DAP, 18-46-0) or Single Super Phosphate (SSP) as basal dose near root zone; maintain soil pH between 6.0 and 7.2 to prevent P fixation.",
                "DAP / SSP Subsidy under Nutrient Based Subsidy (NBS) + PM-PRANAM balanced fertilizer incentives."
            ),
            (
                "Soil Acidity & pH Lockout", "All Crops", "Soil pH",
                "Even when NPK is present, pH < 5.5 or pH > 8.0 locks out Phosphorus and micronutrients, causing secondary deficiency symptoms.",
                "For acidic soil (pH < 5.8), apply agricultural lime (CaCO3) 2-3 weeks before sowing. For alkaline soil (pH > 8.0), apply gypsum and organic matter.",
                "Rashtriya Krishi Vikas Yojana (RKVY) Soil Reclamation & Soil Health Card testing."
            ),
            (
                "Healthy Crop Maintenance", "Ash Gourd, Rice, Wheat, Maize", "Balanced NPK",
                "Deep uniform green foliage, strong turgor, normal internode spacing, and zero marginal necrosis.",
                "Maintain current Soil Health Card schedule; use foliar micronutrient spray only if weather stress (high temp or low rain) occurs.",
                "PM-KISAN & Soil Health Card periodic 2-year re-testing."
            )
        ]
        cur.executemany("""
        INSERT INTO rag_knowledge_base (topic, crop, nutrient, symptoms, remedy, subsidy_scheme)
        VALUES (?, ?, ?, ?, ?, ?)
        """, kb_rows)

    conn.commit()
    conn.close()
