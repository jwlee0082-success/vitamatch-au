FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Impact partner verification — must live in Streamlit's packaged <head>
# so crawlers see it on the initial HTML response (not only via JS).
RUN python - <<'PY'
from pathlib import Path
import streamlit

index = Path(streamlit.__file__).resolve().parent / "static" / "index.html"
meta = (
    '<meta name="impact-site-verification" '
    'value="3997665e-44c6-4071-9961-e0a684f74a3c">'
)
html = index.read_text(encoding="utf-8")
if "impact-site-verification" not in html:
    if "</head>" not in html:
        raise SystemExit(f"no </head> in {index}")
    index.write_text(
        html.replace("</head>", f"    {meta}\n</head>", 1),
        encoding="utf-8",
    )
assert "impact-site-verification" in index.read_text(encoding="utf-8")
print(f"patched {index}")
PY

COPY . .

EXPOSE 8501

CMD ["sh", "-c", "exec streamlit run app.py --server.port ${PORT:-8501} --server.address 0.0.0.0 --server.headless true"]
