.PHONY: install test test-python test-shell lint clean

install:
	./scripts/install.sh

test: test-python test-shell

test-python:
	python3 -m pytest

test-shell:
	bash tests/shell/test_health_check.sh

lint:
	shellcheck scripts/*.sh tests/shell/*.sh

clean:
	rm -rf build dist .pytest_cache .coverage htmlcov src/*.egg-info
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
