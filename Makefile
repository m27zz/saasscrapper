# saasscrapper Makefile

.PHONY: help install dev test lint format clean

help:
	@echo "Available commands:"
	@echo "  make install    Install dependencies"
	@echo "  make dev        Run development server"
	@echo "  make test       Run tests"
	@echo "  make lint       Run linters"
	@echo "  make format     Format code"
	@echo "  make clean      Clean cache files"

install:
	pip install -r requirements.txt
	pip install -r requirements-dev.txt

dev:
	python src/main.py

test:
	pytest -v --cov=. --cov-report=term-missing

lint:
	flake8 . --max-line-length=88 --extend-ignore=E203
	mypy .
	isort --check-only .
	black --check .

format:
	isort .
	black .

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .mypy_cache .coverage htmlcov dist build *.egg-info
