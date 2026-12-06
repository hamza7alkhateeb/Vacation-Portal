.DEFAULT_GOAL := help
DC := docker compose
AS_ME := --user "$(shell id -u):$(shell id -g)"
SERVICE ?= backend

.PHONY: help dev-run dev-run-d stop down restart logs ssh ssh-front \
		migrate makemigrations superuser shell test lint build-front

help:
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | \
	  awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-16s\033[0m %s\n",$$1,$$2}'

dev-run:
	$(DC) up --build

dev-run-d:
	$(DC) up -d --build
	@echo "Backend:  http://localhost:8002"
	@echo "Frontend: http://localhost:5173"

stop: ## Stop containers without removing them
	$(DC) stop

down: ## Stop and remove containers
	$(DC) down

restart:
	$(DC) restart $(SERVICE)

logs:
	$(DC) logs -f $(SERVICE)

ssh:
	$(DC) exec $(SERVICE) sh

ssh-front:
	$(DC) exec frontend sh

migrate:
	$(DC) run --rm $(AS_ME) backend python manage.py migrate

makemigrations:
	$(DC) run --rm $(AS_ME) backend python manage.py makemigrations

superuser:
	$(DC) run --rm backend python manage.py createsuperuser

shell:
	$(DC) run --rm backend python manage.py shell

test:
	$(DC) run --rm backend pytest $(ARGS)

lint: ## Lint frontend (stack must be up)
	$(DC) exec frontend npm run lint

build-front: ## Build frontend (stack must be up)
	$(DC) exec frontend npm run build
