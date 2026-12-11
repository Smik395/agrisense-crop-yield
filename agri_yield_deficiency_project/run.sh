#!/usr/bin/env bash
set -e
python3 -m backend.database
python3 -m ml.random_forest_model
python3 -m ml.leaf_diagnosis
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
