.PHONY: setup dev demo doctor test lint typecheck frontend-build build benchmark-prepare benchmark benchmark-report
export UV_CACHE_DIR ?= .cache/uv

setup:
	uv sync
	pnpm install --frozen-lockfile

dev:
	bash scripts/run_dev.sh

demo:
	$(MAKE) frontend-build
	uv run stepguard demo --host 127.0.0.1 --port 3000

doctor:
	uv run stepguard doctor

test:
	uv run python -m unittest discover -s tests -v

lint:
	uv run ruff check packages/python-sdk tests scripts benchmarks
	pnpm lint

typecheck:
	uv run mypy packages/python-sdk
	pnpm typecheck

frontend-build:
	pnpm build

build:
	$(MAKE) frontend-build
	uv build

benchmark-prepare:
	uv run python scripts/prepare_osworld_slice.py

benchmark:
	uv run python benchmarks/run_offline_fault_injection.py

benchmark-report:
	uv run python scripts/show_benchmark_report.py
