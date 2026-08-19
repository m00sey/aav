.PHONY: help install schemas witnesses demo test docx clean

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  %-12s %s\n", $$1, $$2}'

install:  ## Create the uv venv and install (keri 1.2.x) + dev deps
	uv sync

schemas:  ## SAIDify the JSON Schemas in place
	uv run python scripts/saidify_schemas.py

witnesses:  ## Run the demo witness pool (foreground; Ctrl-C to stop)
	./scripts/run_witnesses.sh

demo:  ## Run the end-to-end demo (witnesses must already be up)
	./scripts/demo.sh

test:  ## Run the test suite
	uv run pytest

docx:  ## Build .docx of the signing doc + implementation guide (pandoc, npx)
	python3 scripts/build_docx.py

clean:  ## Remove emitted artifacts (KELs/TELs/keystores/CESR)
	rm -rf artifacts
