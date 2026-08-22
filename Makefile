.PHONY: setup test lint typecheck ci fmt docker-build run-capture

setup:
	pip install -e ".[dev]"

test:
	pytest -v

lint:
	ruff check .

typecheck:
	mypy src/

# Mirrors exactly what .github/workflows/ci.yml runs, so `make ci` locally
# is the single command that reproduces CI.
ci: lint typecheck test

fmt:
	black .
	ruff check --fix .

docker-build:
	docker build -t signal-noise .

run-capture:
	python -m signal_noise.data.binance_capture --symbol BTCUSDT --duration 30
