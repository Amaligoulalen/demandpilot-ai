FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install dependencies first to benefit from Docker layer caching.
# COPY pyproject.toml requirements.txt ./
# COPY src ./src
# RUN pip install -r requirements.txt
COPY pyproject.toml requirements.txt ./
COPY src ./src
RUN pip install --no-cache-dir --default-timeout=120 --index-url=https://pypi.org/simple -r requirements.txt
COPY frontend ./frontend
COPY .streamlit ./.streamlit
COPY data/sample ./data/sample

EXPOSE 8000 8501

# Default: the API. docker-compose overrides the command for the frontend.
CMD ["uvicorn", "demandpilot.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
