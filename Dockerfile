FROM python:3.11-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY requirements/linux.lock requirements-linux.lock
RUN pip install --no-cache-dir -r requirements-linux.lock
COPY diaguide/ diaguide/
COPY ui/ ui/
COPY cypher/ cypher/
COPY eval/ eval/
COPY tests/ tests/
COPY testset/ testset/
COPY scripts/registre_medical.py scripts/registre_medical.py
ENV RAGAS_DO_NOT_TRACK=true HF_HUB_DISABLE_TELEMETRY=1 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
EXPOSE 8000 8501
CMD ["uvicorn", "diaguide.api:app", "--host", "0.0.0.0", "--port", "8000"]
