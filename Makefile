.PHONY: dev test test-cov migrate upgrade seed seed-reset seed-demo lint format routes shell \
	purge-emails expire-quotes release-reservations rotate-audit clean install help

PY ?= python

help:
	@echo "Targets:"
	@echo "  install              Install requirements.txt"
	@echo "  dev                  flask run with debug + reload"
	@echo "  test                 pytest"
	@echo "  test-cov             pytest with coverage (term + html)"
	@echo "  migrate MSG=...      flask db migrate -m '<MSG>'"
	@echo "  upgrade              flask db upgrade"
	@echo "  seed                 flask seed"
	@echo "  seed-reset           flask seed --reset"
	@echo "  seed-demo            flask seed --demo"
	@echo "  lint                 ruff/pyflakes if available"
	@echo "  format               black if available"
	@echo "  routes               flask routes"
	@echo "  shell                flask shell"
	@echo "  purge-emails         flask cli purge-email-log --days 180"
	@echo "  expire-quotes        flask cli expire-quotes"
	@echo "  release-reservations flask cli release-stale-reservations"
	@echo "  rotate-audit         flask cli rotate-audit-log"
	@echo "  clean                Remove caches + uploads + dev DB (asks first)"

install:
	$(PY) -m pip install -r requirements.txt

dev:
	$(PY) tasks.py dev

test:
	$(PY) tasks.py test

test-cov:
	$(PY) tasks.py test-cov

migrate:
	$(PY) tasks.py migrate "$(MSG)"

upgrade:
	$(PY) tasks.py upgrade

seed:
	$(PY) tasks.py seed

seed-reset:
	$(PY) tasks.py seed-reset

seed-demo:
	$(PY) tasks.py seed-demo

lint:
	$(PY) tasks.py lint

format:
	$(PY) tasks.py format

routes:
	$(PY) tasks.py routes

shell:
	$(PY) tasks.py shell

purge-emails:
	$(PY) tasks.py purge-emails

expire-quotes:
	$(PY) tasks.py expire-quotes

release-reservations:
	$(PY) tasks.py release-reservations

rotate-audit:
	$(PY) tasks.py rotate-audit

clean:
	$(PY) tasks.py clean
