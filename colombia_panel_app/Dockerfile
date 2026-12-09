FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
EXPOSE 7860
CMD ["sh", "-c", "panel serve app.py --address 0.0.0.0 --port ${PORT:-10000} --allow-websocket-origin '*' --static-dirs images=assets/images"]

