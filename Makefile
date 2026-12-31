PY := .venv/bin/python
WAREHOUSE = $(shell databricks warehouses list -o json | python3 -c "import json,sys; print(json.load(sys.stdin)[0]['id'])")

.PHONY: setup test download profile events kafka-up wave status score analysis local-analysis \
	dashboard workbook charts report pipeline deploy run drill drills rerun-drill incremental-check kafka-down

setup:
	python3.12 -m venv .venv && .venv/bin/pip install -q -r requirements.txt
test:
	.venv/bin/ruff check . && .venv/bin/pytest -q
download:
	$(PY) ingest/download.py
profile:
	$(PY) ingest/profile_source.py
events:
	$(PY) ingest/build_events.py && $(PY) billing/invoice.py
kafka-up:
	docker compose up -d --wait
wave:           ## make wave N=1 : publish to Kafka, land, upload
	$(PY) ingest/produce.py $(N) $(if $(filter 1,$(N)),--reset) && $(PY) ingest/land.py $(if $(filter 1,$(N)),--fresh) && $(PY) ingest/upload.py $(N)
deploy:
	$(PY) dashboards/build.py && BUNDLE_VAR_warehouse_id=$(WAREHOUSE) databricks bundle deploy
run:
	BUNDLE_VAR_warehouse_id=$(WAREHOUSE) databricks bundle run metering
status:
	$(PY) scripts/job_status.py
score:
	$(PY) scripts/score.py
analysis: local-analysis
	$(PY) analysis/run_questions.py && $(PY) analysis/forecast.py
local-analysis:
	$(PY) analysis/cache_sim.py && $(PY) analysis/latency.py && $(PY) analysis/rate_limit.py
charts:
	$(PY) dashboards/charts.py
dashboard:
	$(PY) scripts/check_dashboard.py && $(PY) dashboards/board.py
report:
	$(PY) dashboards/report.py
pipeline:       ## picture of the latest job run, from what Databricks recorded
	$(PY) scripts/platform_facts.py && $(PY) dashboards/pipeline.py
workbook:
	$(PY) finance/build_workbook.py
drill:
	$(PY) scripts/kill_drill.py
drills:         ## damage the data on purpose, rebuild months as they closed
	$(PY) scripts/gate_drill.py && $(PY) scripts/close_drill.py
rerun-drill:
	$(PY) scripts/rerun_drill.py
incremental-check:
	$(PY) scripts/check_incremental.py
kafka-down:     ## also deletes the topic data
	docker compose down -v
