# Run from the repository root. Phase 1 targets are local-only and cost nothing.
PY      := .venv/bin/python
CLI     := .venv/bin/migassess
DATA    := data/synthetic
EVID    := evidence/phase-1

.PHONY: setup test generate validate evidence clean

setup:            ## Create the virtualenv and install the assessment package
	python3.13 -m venv .venv
	.venv/bin/pip install --upgrade pip
	.venv/bin/pip install -e "assessment[dev]"

test:             ## Run unit tests
	.venv/bin/pytest -q assessment

generate:         ## Regenerate the synthetic inventory (deterministic)
	$(CLI) generate --out $(DATA)/workloads.json
	$(CLI) convert $(DATA)/workloads.json $(DATA)/workloads.csv

validate:         ## Validate JSON and CSV inventories
	$(CLI) validate $(DATA)/workloads.json
	$(CLI) validate $(DATA)/workloads.csv

evidence:         ## Capture Phase 1 evidence files
	mkdir -p $(EVID)
	.venv/bin/pytest -q assessment > $(EVID)/pytest.txt 2>&1
	$(CLI) validate $(DATA)/workloads.json --report $(EVID)/validation-report.json > $(EVID)/validation.txt
	shasum -a 256 $(DATA)/workloads.json $(DATA)/workloads.csv > $(EVID)/checksums.txt
	@echo "Evidence written to $(EVID)/"

clean:            ## Remove local build artifacts (keeps data and evidence)
	rm -rf out .pytest_cache assessment/.pytest_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
