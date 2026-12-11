import json
import os
import numpy as np
import pandas as pd

from backend.locations import find_zone, get_city_zones

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(BASE_DIR, "data", "agricultural_records.csv")
MODEL_PATH = os.path.join(BASE_DIR, "models", "rf_yield_model.json")

CROP_OPTIMA = {
    "Rice":      {"N": 110.0, "P": 55.0, "K": 50.0, "temp": 27.0, "rain": 1200.0, "ph": 6.4, "base_yield": 44.0},
    "Wheat":     {"N": 120.0, "P": 60.0, "K": 45.0, "temp": 20.0, "rain": 550.0,  "ph": 6.8, "base_yield": 42.0},
    "Ash Gourd": {"N": 90.0,  "P": 50.0, "K": 65.0, "temp": 28.0, "rain": 900.0,  "ph": 6.5, "base_yield": 38.0},
    "Maize":     {"N": 105.0, "P": 52.0, "K": 48.0, "temp": 25.0, "rain": 750.0,  "ph": 6.6, "base_yield": 41.0},
    "Potato":    {"N": 115.0, "P": 65.0, "K": 80.0, "temp": 20.0, "rain": 650.0,  "ph": 6.0, "base_yield": 52.0},
    "Jute":      {"N": 80.0,  "P": 40.0, "K": 45.0, "temp": 28.0, "rain": 1500.0, "ph": 6.4, "base_yield": 28.0},
    "Mustard":   {"N": 85.0,  "P": 45.0, "K": 40.0, "temp": 21.0, "rain": 450.0,  "ph": 6.7, "base_yield": 22.0},
    "Sugarcane": {"N": 150.0, "P": 70.0, "K": 75.0, "temp": 28.0, "rain": 1100.0, "ph": 6.8, "base_yield": 68.0},
    "Cotton":    {"N": 100.0, "P": 50.0, "K": 55.0, "temp": 27.0, "rain": 650.0,  "ph": 7.2, "base_yield": 26.0},
    "Soybean":   {"N": 65.0,  "P": 55.0, "K": 50.0, "temp": 24.0, "rain": 800.0,  "ph": 6.4, "base_yield": 29.0},
    "Groundnut": {"N": 55.0,  "P": 50.0, "K": 45.0, "temp": 27.0, "rain": 700.0,  "ph": 6.3, "base_yield": 25.0},
    "Chickpea":  {"N": 45.0,  "P": 45.0, "K": 35.0, "temp": 22.0, "rain": 480.0,  "ph": 7.0, "base_yield": 21.0},
    "Tomato":    {"N": 110.0, "P": 60.0, "K": 70.0, "temp": 25.0, "rain": 750.0,  "ph": 6.5, "base_yield": 55.0},
    "Banana":    {"N": 140.0, "P": 65.0, "K": 95.0, "temp": 28.0, "rain": 1400.0, "ph": 6.5, "base_yield": 62.0},
    "Millet":    {"N": 65.0,  "P": 35.0, "K": 35.0, "temp": 29.0, "rain": 500.0,  "ph": 6.8, "base_yield": 24.0},
    "Tea":       {"N": 120.0, "P": 45.0, "K": 65.0, "temp": 23.0, "rain": 2200.0, "ph": 5.4, "base_yield": 26.0},
}

CROP_MAP = {name: idx for idx, name in enumerate(CROP_OPTIMA.keys())}
SEASON_MAP = {"Kharif (Summer/Monsoon)": 0, "Rabi (Winter)": 1, "Zaid (Spring)": 2}

FEATURE_COLS = [
    "crop_id", "season_id", "fertility_index",
    "nitrogen", "phosphorus", "potassium",
    "temperature", "rainfall", "soil_ph", "area_ha"
]


class DecisionTreeNode:
    def __init__(self, feature=None, threshold=None, left=None, right=None, value=None):
        self.feature = feature
        self.threshold = threshold
        self.left = left
        self.right = right
        self.value = value

    def to_dict(self):
        if self.value is not None:
            return {"v": float(self.value)}
        return {
            "f": int(self.feature),
            "t": float(self.threshold),
            "l": self.left.to_dict(),
            "r": self.right.to_dict(),
        }

    @classmethod
    def from_dict(cls, d):
        if "v" in d:
            return cls(value=d["v"])
        return cls(
            feature=d["f"],
            threshold=d["t"],
            left=cls.from_dict(d["l"]),
            right=cls.from_dict(d["r"]),
        )


def _best_split(X, y, feature_indices, min_samples_leaf=4):
    n_samples = X.shape[0]
    if n_samples < 2 * min_samples_leaf:
        return None, None, 0.0

    total_sum = np.sum(y)
    total_sq = np.sum(y * y)
    parent_var = total_sq - (total_sum * total_sum) / n_samples

    best_gain = 0.0
    best_feat = None
    best_thresh = None

    for feat in feature_indices:
        col = X[:, feat]
        order = np.argsort(col)
        col_sorted = col[order]
        y_sorted = y[order]

        diffs = np.where(col_sorted[1:] != col_sorted[:-1])[0]
        if len(diffs) == 0:
            continue

        if len(diffs) > 32:
            step = max(1, len(diffs) // 32)
            diffs = diffs[::step]

        cum_sum = np.cumsum(y_sorted)
        cum_sq = np.cumsum(y_sorted * y_sorted)

        for idx in diffs:
            n_left = idx + 1
            n_right = n_samples - n_left
            if n_left < min_samples_leaf or n_right < min_samples_leaf:
                continue

            left_sum = cum_sum[idx]
            right_sum = total_sum - left_sum
            left_var = cum_sq[idx] - (left_sum * left_sum) / n_left
            right_var = (total_sq - cum_sq[idx]) - (right_sum * right_sum) / n_right

            gain = parent_var - (left_var + right_var)
            if gain > best_gain:
                best_gain = gain
                best_feat = feat
                best_thresh = 0.5 * (col_sorted[idx] + col_sorted[idx + 1])

    return best_feat, best_thresh, best_gain


def _build_tree(X, y, depth, max_depth, min_samples_leaf, max_features, rng, importances):
    if depth >= max_depth or len(y) < 2 * min_samples_leaf or np.std(y) < 1e-6:
        return DecisionTreeNode(value=float(np.mean(y)))

    feat_indices = rng.choice(X.shape[1], size=max_features, replace=False)
    feat, thresh, gain = _best_split(X, y, feat_indices, min_samples_leaf)
    if feat is None:
        return DecisionTreeNode(value=float(np.mean(y)))

    importances[feat] += gain
    mask = X[:, feat] <= thresh
    left = _build_tree(X[mask], y[mask], depth + 1, max_depth, min_samples_leaf, max_features, rng, importances)
    right = _build_tree(X[~mask], y[~mask], depth + 1, max_depth, min_samples_leaf, max_features, rng, importances)
    return DecisionTreeNode(feature=feat, threshold=thresh, left=left, right=right)


def _predict_tree(node, x_row):
    while node.value is None:
        if x_row[node.feature] <= node.threshold:
            node = node.left
        else:
            node = node.right
    return node.value


class PureRandomForestRegressor:
    def __init__(self, n_estimators=55, max_depth=12, min_samples_leaf=3, seed=42):
        self.n_estimators = n_estimators
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.seed = seed
        self.trees = []
        self.feature_importances_ = []
        self.metrics_ = {}

    def fit(self, X, y):
        rng = np.random.default_rng(self.seed)
        n_samples, n_features = X.shape
        max_features = max(1, int(n_features * 0.7))
        importances = np.zeros(n_features, dtype=float)
        self.trees = []

        for _ in range(self.n_estimators):
            idx = rng.integers(0, n_samples, size=n_samples)
            tree = _build_tree(
                X[idx], y[idx], 0, self.max_depth, self.min_samples_leaf, max_features, rng, importances
            )
            self.trees.append(tree)

        total_imp = np.sum(importances)
        if total_imp > 0:
            self.feature_importances_ = (importances / total_imp).tolist()
        else:
            self.feature_importances_ = (np.ones(n_features) / n_features).tolist()

    def predict(self, X):
        preds = np.zeros(X.shape[0], dtype=float)
        for i in range(X.shape[0]):
            row = X[i]
            preds[i] = np.mean([_predict_tree(t, row) for t in self.trees])
        return preds

    def save(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        payload = {
            "n_estimators": self.n_estimators,
            "max_depth": self.max_depth,
            "feature_cols": FEATURE_COLS,
            "n_crops": len(CROP_MAP),
            "feature_importances": self.feature_importances_,
            "metrics": self.metrics_,
            "trees": [t.to_dict() for t in self.trees],
        }
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f)

    @classmethod
    def load(cls, path):
        with open(path, "r", encoding="utf-8") as f:
            payload = json.load(f)
        rf = cls(n_estimators=payload["n_estimators"], max_depth=payload["max_depth"])
        rf.feature_importances_ = payload["feature_importances"]
        rf.metrics_ = payload["metrics"]
        rf.trees = [DecisionTreeNode.from_dict(d) for d in payload["trees"]]
        return rf


def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    df = df.dropna().copy()
    df["crop_id"] = df["crop"].map(CROP_MAP).fillna(0).astype(float)
    df["season_id"] = df["season"].map(SEASON_MAP).fillna(0).astype(float)
    df["fertility_index"] = df["fertility_index"].astype(float)
    return df


def train_and_save_model():
    df = pd.read_csv(CSV_PATH)
    df = prepare_dataframe(df)

    split_idx = int(len(df) * 0.8)
    train_df = df.iloc[:split_idx]
    test_df = df.iloc[split_idx:]

    X_train = train_df[FEATURE_COLS].to_numpy(dtype=float)
    y_train = train_df["yield_q_ha"].to_numpy(dtype=float)
    X_test = test_df[FEATURE_COLS].to_numpy(dtype=float)
    y_test = test_df["yield_q_ha"].to_numpy(dtype=float)

    rf = PureRandomForestRegressor(n_estimators=55, max_depth=12, min_samples_leaf=3, seed=42)
    rf.fit(X_train, y_train)
    y_pred = rf.predict(X_test)

    ss_res = float(np.sum((y_test - y_pred) ** 2))
    ss_tot = float(np.sum((y_test - np.mean(y_test)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 0 else 0.0
    rmse = float(np.sqrt(np.mean((y_test - y_pred) ** 2)))
    mae = float(np.mean(np.abs(y_test - y_pred)))

    rf.metrics_ = {
        "train_records": int(len(train_df)),
        "test_records": int(len(test_df)),
        "r2_score": round(r2, 4),
        "rmse_q_ha": round(rmse, 3),
        "mae_q_ha": round(mae, 3),
    }
    rf.save(MODEL_PATH)
    return rf


_CACHED_MODEL = None


def get_model() -> PureRandomForestRegressor:
    global _CACHED_MODEL
    if _CACHED_MODEL is not None:
        return _CACHED_MODEL
    if not os.path.exists(MODEL_PATH):
        _CACHED_MODEL = train_and_save_model()
    else:
        with open(MODEL_PATH, "r", encoding="utf-8") as f:
            meta = json.load(f)
        if meta.get("n_crops") != len(CROP_MAP):
            _CACHED_MODEL = train_and_save_model()
        else:
            _CACHED_MODEL = PureRandomForestRegressor.load(MODEL_PATH)
    return _CACHED_MODEL


def compute_deficiency_risk(crop: str, nitrogen: float, phosphorus: float, potassium: float, soil_ph: float):
    opt = CROP_OPTIMA.get(crop, CROP_OPTIMA["Rice"])
    n_def = max(0.0, (opt["N"] - nitrogen) / opt["N"])
    p_def = max(0.0, (opt["P"] - phosphorus) / opt["P"])
    k_def = max(0.0, (opt["K"] - potassium) / opt["K"])
    ph_stress = abs(soil_ph - opt["ph"]) / 2.5

    overall = float(np.clip((0.45 * n_def + 0.25 * p_def + 0.30 * k_def) * 100.0 + ph_stress * 12.0, 2.0, 95.0))
    return {
        "overall_risk_pct": round(overall, 1),
        "n_deficiency_pct": round(min(98.0, n_def * 100.0), 1),
        "p_deficiency_pct": round(min(98.0, p_def * 100.0), 1),
        "k_deficiency_pct": round(min(98.0, k_def * 100.0), 1),
        "ph_stress_pct": round(min(98.0, ph_stress * 100.0), 1),
    }


def apply_subsidy_to_nutrients(crop: str, nitrogen: float, phosphorus: float, potassium: float, subsidy_inr: float):
    if subsidy_inr <= 0:
        return nitrogen, phosphorus, potassium, 0.0, 0.0, 0.0

    opt = CROP_OPTIMA.get(crop, CROP_OPTIMA["Rice"])
    total_kg_budget = subsidy_inr / 35.0
    n_gap = max(2.0, opt["N"] - nitrogen)
    p_gap = max(1.0, opt["P"] - phosphorus)
    k_gap = max(1.0, opt["K"] - potassium)
    gap_sum = n_gap + p_gap + k_gap

    add_n = min(n_gap * 1.15, total_kg_budget * (n_gap / gap_sum))
    add_p = min(p_gap * 1.15, total_kg_budget * (p_gap / gap_sum))
    add_k = min(k_gap * 1.15, total_kg_budget * (k_gap / gap_sum))

    return (
        round(min(180.0, nitrogen + add_n), 1),
        round(min(110.0, phosphorus + add_p), 1),
        round(min(120.0, potassium + add_k), 1),
        round(add_n, 1),
        round(add_p, 1),
        round(add_k, 1),
    )


def predict_merged(
    country: str,
    state: str,
    city: str,
    zone_name: str,
    crop: str,
    season: str,
    area_ha: float,
    nitrogen: float,
    phosphorus: float,
    potassium: float,
    temperature: float,
    rainfall: float,
    soil_ph: float,
    subsidy_inr: float = 0.0,
):
    rf = get_model()
    crop_id = CROP_MAP.get(crop, 0)
    season_id = SEASON_MAP.get(season, 0)
    zone_info = find_zone(country, state, city, zone_name)
    fertility_idx = float(zone_info["fertility_index"])

    X_base = np.array([[crop_id, season_id, fertility_idx, nitrogen, phosphorus, potassium, temperature, rainfall, soil_ph, area_ha]], dtype=float)
    base_yield = float(rf.predict(X_base)[0])
    base_def = compute_deficiency_risk(crop, nitrogen, phosphorus, potassium, soil_ph)

    new_n, new_p, new_k, add_n, add_p, add_k = apply_subsidy_to_nutrients(crop, nitrogen, phosphorus, potassium, subsidy_inr)
    X_boost = np.array([[crop_id, season_id, fertility_idx, new_n, new_p, new_k, temperature, rainfall, soil_ph, area_ha]], dtype=float)
    boosted_yield = float(rf.predict(X_boost)[0])
    boosted_def = compute_deficiency_risk(crop, new_n, new_p, new_k, soil_ph)

    # Rank locally suitable crops first, using climate + soil match
    candidate_crops = zone_info.get("suitable_crops") or list(CROP_MAP.keys())
    crop_rankings = []
    for c_name in candidate_crops:
        c_id = CROP_MAP.get(c_name, 0)
        X_c = np.array([[c_id, season_id, fertility_idx, new_n, new_p, new_k, temperature, rainfall, soil_ph, area_ha]], dtype=float)
        c_yield = float(rf.predict(X_c)[0])
        c_def = compute_deficiency_risk(c_name, new_n, new_p, new_k, soil_ph)
        crop_rankings.append({
            "crop": c_name,
            "predicted_yield_q_ha": round(c_yield, 2),
            "deficiency_risk_pct": c_def["overall_risk_pct"],
        })
    crop_rankings.sort(key=lambda x: x["predicted_yield_q_ha"] - 0.15 * x["deficiency_risk_pct"], reverse=True)

    city_zones = get_city_zones(country, state, city)
    zone_comparison = []
    for z in city_zones:
        X_z = np.array([[crop_id, season_id, float(z["fertility_index"]), new_n, new_p, new_k, temperature, rainfall, soil_ph, area_ha]], dtype=float)
        zone_comparison.append({
            "zone_name": z["zone_name"],
            "soil_type": z["soil_type"],
            "predicted_yield_q_ha": round(float(rf.predict(X_z)[0]), 2),
        })

    opt = CROP_OPTIMA.get(crop, CROP_OPTIMA["Rice"])
    suggestions = []
    suggestions.append(f"Selected Zone: {zone_info['zone_name']} ({zone_info['soil_type']}, {city}, {state}).")
    suggestions.append(f"Locally Suited Crops for this Soil: {', '.join(candidate_crops)}.")
    if nitrogen < opt["N"] * 0.85:
        suggestions.append(f"Nitrogen is below optimal ({nitrogen} vs {opt['N']} kg/ha). Apply split Neem-Coated Urea to cut N-deficiency risk.")
    if phosphorus < opt["P"] * 0.85:
        suggestions.append(f"Phosphorus is low ({phosphorus} vs {opt['P']} kg/ha). Add basal DAP/SSP to boost root vigor and yield.")
    if potassium < opt["K"] * 0.85:
        suggestions.append(f"Potassium is low ({potassium} vs {opt['K']} kg/ha). Apply MOP (Muriate of Potash) to prevent leaf-margin scorching.")
    if soil_ph < 5.8 and crop != "Tea":
        suggestions.append(f"Soil is acidic (pH {soil_ph}). Apply agricultural lime before sowing to unlock Phosphorus availability.")
    elif soil_ph > 7.8:
        suggestions.append(f"Soil is alkaline (pH {soil_ph}). Incorporate gypsum and organic compost to prevent micronutrient lockout.")
    if subsidy_inr > 0:
        suggestions.append(
            f"Subsidy of ₹{subsidy_inr:.0f}/ha adds +{add_n} kg N, +{add_p} kg P, +{add_k} kg K -> "
            f"yield rises from {base_yield:.1f} to {boosted_yield:.1f} q/ha and deficiency drops from {base_def['overall_risk_pct']}% to {boosted_def['overall_risk_pct']}%."
        )

    return {
        "zone_info": zone_info,
        "baseline": {
            "yield_q_ha": round(base_yield, 2),
            "total_production_q": round(base_yield * area_ha, 2),
            "deficiency": base_def,
        },
        "with_subsidy": {
            "subsidy_inr": subsidy_inr,
            "added_nutrients": {"N": add_n, "P": add_p, "K": add_k},
            "new_nutrients": {"N": new_n, "P": new_p, "K": new_k},
            "yield_q_ha": round(boosted_yield, 2),
            "total_production_q": round(boosted_yield * area_ha, 2),
            "deficiency": boosted_def,
        },
        "recommended_crop": crop_rankings[0]["crop"],
        "crop_rankings": crop_rankings,
        "zone_comparison": zone_comparison,
        "suggestions": suggestions,
        "model_metrics": rf.metrics_,
    }


def simulate_nutrient_sweep(
    country: str,
    state: str,
    city: str,
    zone_name: str,
    crop: str,
    season: str,
    area_ha: float,
    nitrogen: float,
    phosphorus: float,
    potassium: float,
    temperature: float,
    rainfall: float,
    soil_ph: float,
    sweep_target: str = "nitrogen",
):
    rf = get_model()
    crop_id = CROP_MAP.get(crop, 0)
    season_id = SEASON_MAP.get(season, 0)
    fertility_idx = float(find_zone(country, state, city, zone_name)["fertility_index"])

    if sweep_target == "nitrogen":
        levels = [20, 40, 60, 80, 100, 120, 140, 160]
    elif sweep_target == "phosphorus":
        levels = [10, 25, 40, 55, 70, 85, 100]
    elif sweep_target == "potassium":
        levels = [10, 25, 40, 55, 70, 85, 100]
    else:
        levels = [0, 1000, 2000, 3000, 4000, 5000]

    points = []
    for val in levels:
        n, p, k = nitrogen, phosphorus, potassium
        if sweep_target == "nitrogen":
            n = float(val)
        elif sweep_target == "phosphorus":
            p = float(val)
        elif sweep_target == "potassium":
            k = float(val)
        else:
            n, p, k, _, _, _ = apply_subsidy_to_nutrients(crop, nitrogen, phosphorus, potassium, float(val))

        X = np.array([[crop_id, season_id, fertility_idx, n, p, k, temperature, rainfall, soil_ph, area_ha]], dtype=float)
        y_pred = float(rf.predict(X)[0])
        d = compute_deficiency_risk(crop, n, p, k, soil_ph)
        points.append({
            "level": val,
            "yield_q_ha": round(y_pred, 2),
            "deficiency_risk_pct": d["overall_risk_pct"],
        })

    return {"sweep_target": sweep_target, "points": points}
