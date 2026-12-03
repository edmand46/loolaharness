PY := .venv/bin/python
UV := uv
LINT := $(PY) -m ruff check loolaharness agent2.py test_contract.py test_units.py
PYTEST := $(PY) -m pytest test_contract.py test_units.py -q
FIXTURE ?= sample
BENCH_TASK ?=
MODES ?=
REPEATS ?=

.PHONY: setup test benchmarks benchmark-longrange clean

setup:
	$(UV) venv --python 3.13
	$(UV) pip install -r requirements.txt -r requirements-dev.txt

# PYTEST: test_contract.py replays every test_smoke2 scenario and holds its traces and
# console output against test_contract_golden.json; test_units.py covers the pure functions.
test:
	$(PY) test_smoke.py
	$(PY) test_smoke2.py
	$(PYTEST)
	$(LINT)

# Tool-loading benchmark: baseline vs static vs dynamic on the small fixture.
benchmarks:
	$(PY) benchmarks/run.py --fixture $(FIXTURE) $(if $(MODES),--modes $(MODES),) $(if $(BENCH_TASK),--task "$(BENCH_TASK)",) $(if $(REPEATS),--repeat $(REPEATS),)

# Context-retention benchmark: compaction every few turns vs an oracle run without compaction.
benchmark-longrange:
	$(PY) benchmarks/run.py --fixture longrange $(if $(MODES),--modes $(MODES),) $(if $(REPEATS),--repeat $(REPEATS),)

clean:
	rm -rf benchmarks/runs traces .smoke2
	find . -path ./.venv -prune -o -name '__pycache__' -type d -prune -exec rm -rf {} +
