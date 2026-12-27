FROM python:3.12-slim
WORKDIR /srv
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY src ./src
COPY app ./app
COPY reports ./reports
COPY samples ./samples
COPY .streamlit ./.streamlit
COPY data/processed/replay.parquet ./data/processed/replay.parquet
EXPOSE 8501
CMD ["streamlit", "run", "app/app.py", "--server.address=0.0.0.0", "--server.port=8501"]
