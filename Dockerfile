
FROM python:3.11 AS builder
WORKDIR /install
RUN pip install --upgrade pip
COPY requirements.txt .
RUN pip install --no-cache-dir --prefix="/install" -r requirements.txt


FROM python:3.11-slim AS final
WORKDIR /app
COPY --from=builder /install /usr/local
COPY ./app .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
