.PHONY: check up down ps

PROMETHEUS_IMAGE := prom/prometheus:v3.16.0
PROMTOOL := docker run --rm --network none --entrypoint /bin/promtool \
	-v "$(CURDIR)/prometheus:/config:ro" -w /config $(PROMETHEUS_IMAGE)

check:
	docker compose config --quiet
	python3 -m json.tool grafana/audfond.json >/dev/null
	$(PROMTOOL) check config prometheus.yml
	$(PROMTOOL) test rules alerts.test.yml

up:
	docker compose up -d

down:
	docker compose down

ps:
	docker compose ps
