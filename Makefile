.PHONY: test bench validate run compose-up compose-down
test:
	python -m pytest tests -q
bench:
	python scripts/benchmark.py
validate:
	python scripts/validate_manifests.py
run:
	uvicorn app.main:app --reload --port 8000
compose-up:
	docker compose up --build
compose-down:
	docker compose down
