.PHONY: up down logs build test lint db-shell backup check-env smoke restore-test migrate historical export-data train calibrate-irc load-events evaluate-alerts

up: check-env
	docker compose up -d --build

down:
	docker compose down

build:
	docker compose build

logs:
	docker compose logs -f --tail=100

test:
	python3 -m compileall services/ml services/ingestion services/ml-training
	cd services/frontend && npm install && npm run build
	cd services/api && npm install && npm run build

db-shell:
	docker compose exec postgres psql -U $${POSTGRES_USER:-climasense} -d $${POSTGRES_DB:-climasense}

backup:
	./ops/backup.sh

check-env:
	./ops/validate-env.sh

smoke:
	./ops/smoke-test.sh

restore-test:
	./ops/restore-test.sh "$${BACKUP:?Use BACKUP=backups/climasense-*.dump}"

migrate:
	./ops/migrate.sh

historical:
	docker compose run --rm ingestion python -m app.historical --start "$${START:?Use START=YYYY-MM-DD}" --end "$${END:?Use END=YYYY-MM-DD}"

export-data:
	./ops/export-training-data.sh "$${OUTPUT:-data/observations.csv}"

train:
	docker compose --profile training run --rm training --input /data/observations.csv --output /models --epochs "$${EPOCHS:-30}" --batch-size "$${BATCH_SIZE:-32}"

load-events:
	docker compose --profile training run --rm -v "$$(pwd)/$${EVENTS:?Use EVENTS=data/events.csv}:/events.csv:ro" training python load_events.py --input /events.csv

calibrate-irc:
	docker compose --profile training run --rm training python calibrate_irc.py --min-events "$${MIN_EVENTS:-10}"

evaluate-alerts:
	docker compose --profile training run --rm training python evaluate_alerts.py --tolerance-hours "$${TOLERANCE_HOURS:-6}"
