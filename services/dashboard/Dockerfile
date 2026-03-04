FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app

WORKDIR /app

COPY . /app

RUN python -m pip install --upgrade pip && \
    pip install \
      streamlit \
      pandas \
      plotly \
      pyyaml \
      pydantic-settings \
      "psycopg[binary]" \
      ib-async

EXPOSE 8501

CMD ["streamlit", "run", "services/dashboard/app.py", "--server.port", "8501", "--server.headless", "true"]
