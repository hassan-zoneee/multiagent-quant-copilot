.PHONY: hello test lint api

hello:
	python scripts/hello_llm.py

test:
	pytest -q

lint:
	-ruff check . --fix
	ruff format .
	ruff check .

api:
	uvicorn copilot.api:app --app-dir src --reload
