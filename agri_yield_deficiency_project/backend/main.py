import os
from typing import Optional
import pandas as pd
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.database import (
    CSV_PATH,
    authenticate_farmer,
    create_farmer,
    generate_and_seed_data,
    get_connection,
    get_farmer_by_token,
)
from backend.locations import LOCATIONS_DATA, get_city_zones
from ml.leaf_diagnosis import SAMPLES_DIR, analyze_leaf_image, ensure_sample_leaves
from ml.rag_engine import retrieve_rag_advice
from ml.random_forest_model import get_model, predict_merged, simulate_nutrient_sweep
from ml.weather_models import forecast_rainfall_simple_rnn, forecast_temperature_lstm

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRONTEND_DIR = os.path.join(BASE_DIR, "frontend")

app = FastAPI(
    title="AgriSense AI — Crop Yield & Nutrient Deficiency Intelligence",
    version="2.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    generate_and_seed_data()
    get_model()
    ensure_sample_leaves()


class SignUpRequest(BaseModel):
    full_name: str = Field(min_length=2)
    username: str = Field(min_length=3)
    password: str = Field(min_length=4)


class LoginRequest(BaseModel):
    username: str
    password: str


class YieldRequest(BaseModel):
    country: str = Field(default="India")
    state: str = Field(default="West Bengal")
    city: str = Field(default="Howrah")
    zone_name: str = Field(default="Uluberia Lower Gangetic Alluvial Block")
    crop: str = Field(default="Rice")
    season: str = Field(default="Kharif (Summer/Monsoon)")
    area_ha: float = Field(default=2.0, ge=0.1, le=500.0)
    nitrogen: float = Field(default=78.0, ge=0.0, le=200.0)
    phosphorus: float = Field(default=42.0, ge=0.0, le=120.0)
    potassium: float = Field(default=45.0, ge=0.0, le=120.0)
    temperature: float = Field(default=27.5, ge=5.0, le=45.0)
    rainfall: float = Field(default=1480.0, ge=50.0, le=2500.0)
    soil_ph: float = Field(default=6.4, ge=4.0, le=9.5)
    subsidy_inr: float = Field(default=2000.0, ge=0.0, le=15000.0)


class SweepRequest(YieldRequest):
    sweep_target: str = Field(default="nitrogen")


class RagQuery(BaseModel):
    query: str
    crop: str = ""
    deficiency_class: str = ""


if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def serve_index():
    index_path = os.path.join(FRONTEND_DIR, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "AgriSense AI API is running. Visit /docs for Swagger UI."}


@app.get("/api/health")
def health():
    rf = get_model()
    return {"status": "ok", "model_metrics": rf.metrics_}


@app.get("/api/locations")
def get_locations():
    return {"locations": LOCATIONS_DATA}


@app.get("/api/zones")
def get_zones(country: str, state: str, city: str):
    return {"zones": get_city_zones(country, state, city)}


@app.post("/api/auth/signup")
def auth_signup(req: SignUpRequest):
    res = create_farmer(req.full_name, req.username, req.password)
    if res is None:
        raise HTTPException(status_code=400, detail="An account with this username/phone/email already exists.")
    return res


@app.post("/api/auth/login")
def auth_login(req: LoginRequest):
    res = authenticate_farmer(req.username, req.password)
    if res is None:
        raise HTTPException(status_code=401, detail="Invalid username or password.")
    return res


@app.get("/api/auth/me")
def auth_me(x_auth_token: Optional[str] = Header(default=None)):
    farmer = get_farmer_by_token(x_auth_token)
    if not farmer:
        raise HTTPException(status_code=401, detail="Not authenticated")
    return {"farmer": farmer}


@app.get("/api/correlations")
def get_correlations():
    df = pd.read_csv(CSV_PATH)
    cols = ["nitrogen", "phosphorus", "potassium", "rainfall", "temperature", "soil_ph", "yield_q_ha", "deficiency_score"]
    corr = df[cols].corr().round(3)

    yield_corr = {
        "Nitrogen (N)": float(corr.loc["nitrogen", "yield_q_ha"]),
        "Phosphorus (P)": float(corr.loc["phosphorus", "yield_q_ha"]),
        "Potassium (K)": float(corr.loc["potassium", "yield_q_ha"]),
        "Rainfall (mm)": float(corr.loc["rainfall", "yield_q_ha"]),
        "Temperature (C)": float(corr.loc["temperature", "yield_q_ha"]),
        "Soil pH": float(corr.loc["soil_ph", "yield_q_ha"]),
        "Deficiency Score": float(corr.loc["deficiency_score", "yield_q_ha"]),
    }

    zone_means = (
        df.groupby(["city", "zone_name"])
        .agg(mean_yield=("yield_q_ha", "mean"), mean_deficiency=("deficiency_score", "mean"), count=("yield_q_ha", "count"))
        .round(2)
        .reset_index()
        .to_dict(orient="records")
    )

    rf = get_model()
    return {
        "yield_correlations": yield_corr,
        "zone_summary": zone_means,
        "model_metrics": rf.metrics_,
        "record_count": int(len(df)),
    }


@app.post("/api/predict-yield")
def api_predict_yield(req: YieldRequest, x_auth_token: Optional[str] = Header(default=None)):
    farmer = get_farmer_by_token(x_auth_token)
    farmer_id = farmer["id"] if farmer else None

    result = predict_merged(
        country=req.country,
        state=req.state,
        city=req.city,
        zone_name=req.zone_name,
        crop=req.crop,
        season=req.season,
        area_ha=req.area_ha,
        nitrogen=req.nitrogen,
        phosphorus=req.phosphorus,
        potassium=req.potassium,
        temperature=req.temperature,
        rainfall=req.rainfall,
        soil_ph=req.soil_ph,
        subsidy_inr=req.subsidy_inr,
    )

    conn = get_connection()
    conn.execute(
        """
        INSERT INTO predictions_log (
            farmer_id, country, state, city, zone_name,
            crop, season, area_ha, nitrogen, phosphorus, potassium,
            temperature, rainfall, soil_ph, subsidy_inr,
            predicted_yield_q_ha, boosted_yield_q_ha, deficiency_risk_pct, boosted_deficiency_pct
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            farmer_id, req.country, req.state, req.city, req.zone_name,
            req.crop, req.season, req.area_ha,
            req.nitrogen, req.phosphorus, req.potassium,
            req.temperature, req.rainfall, req.soil_ph, req.subsidy_inr,
            result["baseline"]["yield_q_ha"],
            result["with_subsidy"]["yield_q_ha"],
            result["baseline"]["deficiency"]["overall_risk_pct"],
            result["with_subsidy"]["deficiency"]["overall_risk_pct"],
        ),
    )
    conn.commit()
    conn.close()
    return result


@app.post("/api/simulate-whatif")
def api_simulate_whatif(req: SweepRequest):
    return simulate_nutrient_sweep(
        country=req.country,
        state=req.state,
        city=req.city,
        zone_name=req.zone_name,
        crop=req.crop,
        season=req.season,
        area_ha=req.area_ha,
        nitrogen=req.nitrogen,
        phosphorus=req.phosphorus,
        potassium=req.potassium,
        temperature=req.temperature,
        rainfall=req.rainfall,
        soil_ph=req.soil_ph,
        sweep_target=req.sweep_target,
    )


@app.get("/api/weather-forecast")
def api_weather_forecast():
    return {
        "rainfall_rnn": forecast_rainfall_simple_rnn(),
        "temperature_lstm": forecast_temperature_lstm(),
    }


@app.get("/api/sample-leaf/{sample_name}")
def get_sample_leaf(sample_name: str):
    allowed = {
        "healthy": "sample_healthy.png",
        "nitrogen": "sample_nitrogen_deficient.png",
        "potassium": "sample_potassium_deficient.png",
    }
    fname = allowed.get(sample_name)
    if not fname:
        raise HTTPException(status_code=404, detail="Sample not found")
    return FileResponse(os.path.join(SAMPLES_DIR, fname))


@app.post("/api/diagnose-leaf")
async def api_diagnose_leaf(
    crop_species: str = Form(default="Ash Gourd"),
    growth_stage: str = Form(default="Vegetative / Growing"),
    sample_name: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
    x_auth_token: Optional[str] = Header(default=None),
):
    farmer = get_farmer_by_token(x_auth_token)
    farmer_id = farmer["id"] if farmer else None

    if file is not None:
        img_bytes = await file.read()
        img_name = file.filename or "uploaded_leaf.png"
    elif sample_name:
        allowed = {
            "healthy": "sample_healthy.png",
            "nitrogen": "sample_nitrogen_deficient.png",
            "potassium": "sample_potassium_deficient.png",
        }
        fname = allowed.get(sample_name)
        if not fname:
            raise HTTPException(status_code=400, detail="Unknown sample_name")
        with open(os.path.join(SAMPLES_DIR, fname), "rb") as f:
            img_bytes = f.read()
        img_name = fname
    else:
        raise HTTPException(status_code=400, detail="Provide an image file or sample_name.")

    diag = analyze_leaf_image(img_bytes, crop_species=crop_species, growth_stage=growth_stage)
    rag = retrieve_rag_advice(
        query=f"{crop_species} {diag['predicted_class']}",
        crop=crop_species,
        deficiency_class=diag["predicted_class"],
    )

    conn = get_connection()
    conn.execute(
        """
        INSERT INTO leaf_diagnoses (
            farmer_id, image_name, crop_species, predicted_class, confidence,
            green_ratio, yellow_ratio, brown_ratio, estimated_yield_loss_pct, recommendation
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            farmer_id,
            img_name,
            crop_species,
            diag["predicted_class"],
            diag["confidence_pct"],
            diag["opencv_features"]["green_ratio_pct"],
            diag["opencv_features"]["yellow_chlorosis_pct"],
            diag["opencv_features"]["brown_necrosis_pct"],
            diag["estimated_yield_loss_pct"],
            rag["answer"],
        ),
    )
    conn.commit()
    conn.close()

    return {**diag, "image_name": img_name, "rag_advice": rag}


@app.post("/api/rag-chat")
def api_rag_chat(body: RagQuery):
    return retrieve_rag_advice(body.query, crop=body.crop, deficiency_class=body.deficiency_class)


@app.get("/api/history")
def api_history(x_auth_token: Optional[str] = Header(default=None)):
    farmer = get_farmer_by_token(x_auth_token)
    conn = get_connection()
    if farmer:
        preds = [
            dict(r) for r in conn.execute(
                "SELECT * FROM predictions_log WHERE farmer_id = ? OR farmer_id IS NULL ORDER BY id DESC LIMIT 15",
                (farmer["id"],),
            ).fetchall()
        ]
        leaves = [
            dict(r) for r in conn.execute(
                "SELECT * FROM leaf_diagnoses WHERE farmer_id = ? OR farmer_id IS NULL ORDER BY id DESC LIMIT 15",
                (farmer["id"],),
            ).fetchall()
        ]
    else:
        preds = [dict(r) for r in conn.execute("SELECT * FROM predictions_log ORDER BY id DESC LIMIT 15").fetchall()]
        leaves = [dict(r) for r in conn.execute("SELECT * FROM leaf_diagnoses ORDER BY id DESC LIMIT 15").fetchall()]
    conn.close()
    return {"predictions": preds, "leaf_diagnoses": leaves}
