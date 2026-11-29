.PHONY: test run demo
test:
	python -m pytest -q
run:
	python -m appeals --demo
demo:
	python scripts/demo_walkthrough.py
