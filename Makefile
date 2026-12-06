.PHONY: run test backend frontend

run:
	PYTHONPATH=src python -m apms.cli

test:
	PYTHONPATH=src:backend pytest tests -v

backend:
	cd backend && PYTHONPATH=../src:. uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

frontend:
	cd frontend && npm run dev
