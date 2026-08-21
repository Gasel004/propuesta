FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY train.py science.py calibrate_irc.py load_events.py evaluate_alerts.py ./
ENTRYPOINT ["python", "train.py"]
