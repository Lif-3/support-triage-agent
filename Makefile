.PHONY: install run demo test eval eval-baseline docker

install:
	python -m pip install -r requirements-dev.txt

run:
	uvicorn app.main:app --reload

demo:
	DEMO_MODE=1 uvicorn app.main:app --reload

test:
	DEMO_MODE=1 pytest -q

eval:
	python -m evals.run

eval-baseline:
	python -m evals.run --baseline

docker:
	docker compose up --build
