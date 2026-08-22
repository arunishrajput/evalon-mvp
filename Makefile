.PHONY: up down logs migrate seed test shell ps model-status model-unlock db-reset

up:
	docker compose up -d --build

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	@echo "not implemented yet"

seed:
	@echo "not implemented yet"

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
	@echo "not implemented yet"
