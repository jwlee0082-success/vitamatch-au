FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Patch helper + start script first so build can verify Streamlit's shell HTML.
COPY ensure_impact_meta.py start.sh ./
RUN chmod +x start.sh

# Build-time: find every index.html, patch Streamlit static/index.html <head>, verify.
RUN python ensure_impact_meta.py --strict \
 && python -c "from ensure_impact_meta import served_streamlit_index_html, IMPACT_META_TAG; \
p=served_streamlit_index_html(); assert p; text=p.read_text(encoding='utf-8'); \
assert IMPACT_META_TAG in text; \
assert text.lower().find('<head') < text.find(IMPACT_META_TAG) < text.lower().find('</head>'); \
print('[impact-meta] DOCKER BUILD VERIFY PASS:', p); \
print('[impact-meta] DOCKER BUILD EXACT:', IMPACT_META_TAG in text); \
print('[impact-meta] DOCKER BUILD LINE:', next(l.strip() for l in text.splitlines() if 'impact-site-verification' in l)); \
print('[impact-meta] DOCKER BUILD OFFSET:', text.find('impact-site-verification'))"

COPY . .
RUN chmod +x start.sh

# Final image proof after full COPY.
RUN python ensure_impact_meta.py --strict \
 && python -c "from ensure_impact_meta import served_streamlit_index_html, IMPACT_META_TAG; \
p=served_streamlit_index_html(); assert p; text=p.read_text(encoding='utf-8'); \
assert IMPACT_META_TAG in text; \
print('[impact-meta] DOCKER FINAL VERIFY PASS:', p); \
print('[impact-meta] DOCKER FINAL LINE:', next(l.strip() for l in text.splitlines() if 'impact-site-verification' in l)); \
print('[impact-meta] DOCKER FINAL OFFSET:', text.find('impact-site-verification'))"

EXPOSE 8501

# Runtime: patch again (in case layers/venv differ) then boot Streamlit.
CMD ["./start.sh"]
