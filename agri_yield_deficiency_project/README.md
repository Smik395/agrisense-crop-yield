# AgriSense AI — Merged Crop Yield Prediction & Nutrient Deficiency Intelligence

A full-stack agricultural AI platform merging **Paper 1 (Crop Yield Prediction)** and **Paper 2 (Early Crop Leaf Nutrient Deficiency Diagnosis)** into an interactive decision-support system.

## Architecture Overview

- **Frontend (`frontend/`)**: Responsive HTML5/CSS3/JS dashboard with Chart.js visualizations:
  1. **Yield & Nutrient Simulator**: Interactive sliders for Soil Health Card inputs (N, P, K, pH), Weather (Temperature, Rainfall), Area (A/B/C), and **Fertilizer / Government Subsidy (INR/ha)**. Displays Baseline vs. Boosted bar charts, What-If sensitivity curves (increasing N/P/K/Subsidy -> lower deficiency & higher yield), Area A/B/C comparison, and actionable suggestions.
  2. **Leaf Deficiency Diagnosis**: Upload a crop leaf image (or test built-in Healthy, Nitrogen-Deficient, Potassium-Deficient samples) through OpenCV HSV/edge processing + Fuzzy Logic rules, linked to estimated crop yield loss (%) and RAG remedies.
  3. **Correlations & Weather Models**: Pearson correlation chart (Rainfall, N, P, K, Temp, pH vs. Yield), Random Forest evaluation (800 train / 200 test), Simple RNN Rainfall forecast, and LSTM Temperature forecast.
  4. **SQLite Database Logs**: Live view of saved predictions, leaf diagnoses, and soil records.
- **Backend (`backend/main.py`)**: FastAPI REST API serving ML inference, simulations, OpenCV image analysis, RAG chat, and static frontend.
- **Database (`backend/database.py`, `data/agri_system.db`)**: SQLite database with `soil_records` (1,000 calibrated records), `predictions_log`, `leaf_diagnoses`, and `rag_knowledge_base`.
- **ML Pipeline (`ml/`)**:
  - `random_forest_model.py`: Pure-NumPy Random Forest Regressor (800/200 train/test split), deficiency risk scorer, and subsidy-to-NPK impact simulator.
  - `weather_models.py`: Simple RNN (Rainfall) and LSTM (Temperature) time-series forecasting modules.
  - `leaf_diagnosis.py`: OpenCV (`cv2`) HSV/LAB chlorosis & necrosis segmentation + Fuzzy Logic membership rules.
  - `rag_engine.py`: SQLite-backed agricultural RAG retriever.

## Quick Start

```bash
pip install -r requirements.txt
chmod +x run.sh
./run.sh
```

Then open **http://localhost:8000** in your browser (or **http://localhost:8000/docs** for the interactive Swagger API).
