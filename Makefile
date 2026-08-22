.PHONY: up down logs migrate seed test shell ps model-status model-unlock db-reset

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m scripts.seed

test:
	@echo "not implemented yet"

shell:
	docker compose exec backend /bin/bash

ps:
	docker compose ps

model-status:
	@echo "not implemented yet"

model-unlock:
	@echo "not implemented yet"

db-reset:
	docker compose exec postgres psql -U evalon -d evalon -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	docker compose exec backend alembic upgrade head
