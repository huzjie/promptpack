.PHONY: test doctor lint build verify verify-fast examples

test:
	python -m unittest discover -s tests -q

doctor:
	python -m promptpack doctor --pack pack

lint:
	python -m promptpack lint --pack pack --strict

build:
	python -m promptpack build --pack pack

examples:
	python tools/run_examples.py

verify-fast:
	python scripts/verify_all.py --fast

verify:
	python scripts/verify_all.py
