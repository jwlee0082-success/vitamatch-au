FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy the Impact meta patch helper before the rest of the app so Docker
# build can verify Streamlit's packaged index.html independently.
COPY ensure_impact_meta.py .

# Impact partner verification — must live in Streamlit's packaged <head>
# so crawlers see it on the initial HTML response (not only via JS).
RUN python ensure_impact_meta.py --strict \
 && python -c "from ensure_impact_meta import find_streamlit_index_html, _meta_present; \
p=find_streamlit_index_html(); assert p and _meta_present(p.read_text(encoding='utf-8')); \
print('[impact-meta] DOCKER BUILD VERIFY PASS:', p)"

COPY . .

# Re-run after full COPY in case the image layer order changes Streamlit path;
# still fails the build if the meta is missing.
RUN python ensure_impact_meta.py --strict \
 && python -c "from ensure_impact_meta import find_streamlit_index_html, _meta_present; \
p=find_streamlit_index_html(); assert p and _meta_present(p.read_text(encoding='utf-8')); \
print('[impact-meta] DOCKER FINAL VERIFY PASS:', p)"

EXPOSE 8501

CMD ["sh", "-c", "python ensure_impact_meta.py --strict && exec streamlit run app.py --server.port ${PORT:-8501} --server.address 0.0.0.0 --server.headless true"]
