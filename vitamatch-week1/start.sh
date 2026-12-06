#!/bin/sh
# Railway / Docker entry: patch Streamlit static/index.html then start the app.
set -eu

echo "[impact-meta] start.sh: begin Impact + Commission Factory <head> patch before Streamlit boot"
python ensure_impact_meta.py --strict
echo "[impact-meta] start.sh: head metas verified; launching Streamlit"

exec streamlit run app.py \
  --server.port "${PORT:-8501}" \
  --server.address 0.0.0.0 \
  --server.headless true
