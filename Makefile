.PHONY: setup test lint fmt docker-build run-capture

setup:
	pip install -e ".[dev]"

test:
	pytest -v

lint:
	ruff check .

fmt:
	black .
	ruff check --fix .

docker-build:
	docker build -t signal-noise .

run-capture:
	python -m signal_noise.data.binance_capture --symbol BTCUSDT --duration 30
