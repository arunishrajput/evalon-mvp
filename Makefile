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
	docker compose exec backend python -m scripts.seed $(filter-out --,$(filter-out $@,$(MAKECMDGOALS)))

# lets `make seed -- --with-evaluations` pass the trailing flag through to
# scripts.seed instead of make trying (and failing) to build it as a target
%:
	@:

test:
	docker compose exec backend pytest -v

shell:
	docker compose exec backend /bin/bash

ps:
	docker compose ps

model-status:
	docker compose exec backend python -c "import asyncio, json; from app.core.model_queue import get_model_queue_manager; print(json.dumps(asyncio.run(get_model_queue_manager().health_check()), indent=2))"

model-unlock:
	docker compose exec redis redis-cli DEL evalon:model:lock evalon:model:embed_lock evalon:model:current evalon:model:waiting

db-reset:
	docker compose exec postgres psql -U evalon -d evalon -c "DROP SCHEMA public CASCADE; CREATE SCHEMA public;"
	docker compose exec backend alembic upgrade head
