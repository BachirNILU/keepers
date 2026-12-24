.PHONY: dev web run test check eval clean

dev:            ## install everything for development
	uv sync --all-extras
	cd web && npm ci
	uv run pre-commit install

web:            ## build the interface into the Python package
	cd web && npm run build

run: web        ## start Keepers from the source tree
	uv run keepers

test:           ## all tests, Python and web
	uv run pytest -q
	cd web && npx vitest run

check: test     ## what CI runs
	uv run ruff check . && uv run ruff format --check .
	uv run pyright
	cd web && npx tsc --noEmit
	uv run python evals/run.py

eval:           ## measure culling, guard and visual search on the generated shoot
	uv run python evals/run.py --visual

clean:
	rm -rf dist build src/keepers/static web/node_modules .pytest_cache .ruff_cache
