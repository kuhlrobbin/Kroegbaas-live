FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py payments.py mailauth.py socialauth.py registry.py admin.py catalog.json SUPABASE.sql ./
COPY web ./web
COPY apply_ui_update.py ./
RUN python apply_ui_update.py
ENV PORT=8080 KB_DEMO=0
EXPOSE 8080
CMD ["python","server.py"]
