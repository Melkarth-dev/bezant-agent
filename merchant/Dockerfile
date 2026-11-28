FROM python:3.12-slim

WORKDIR /srv/merchant

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app

ENV SHOP_DB_PATH=/srv/merchant/data/shop.db
EXPOSE 8000

CMD ["sh", "-c", "python -m app.seed --force && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
