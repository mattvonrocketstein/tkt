# docs site: render *.md.j2 into .stage/, then mkdocs builds site/ from it; run from the repo root as make -C docs <target>
PYTHON ?= python3
VENV ?= .venv
STAGE ?= .stage
SITE ?= site
PORT ?= 8417

MKDOCS = $(VENV)/bin/mkdocs

.PHONY: build readme render stage serve deploy clean init
.SILENT:
.DEFAULT_GOAL := build

init: $(MKDOCS)

$(MKDOCS):
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet -e '..[docs]'
	echo "tkt docs: env ready in docs/$(VENV)"

stage:
	rm -rf $(STAGE)
	mkdir -p $(STAGE)
	cp -R img $(STAGE)/img

render: init stage
	$(VENV)/bin/python tools/render.py . $(STAGE)

# the repo README and each plugins/<name>/README.md, rendered for GitHub; the top-level make docs then fills headers
readme: init
	$(VENV)/bin/python tools/render.py --github . ..

build: render
	$(MKDOCS) build --clean --quiet --strict
	echo "tkt docs: site built in docs/$(SITE)"

# a running mkdocs on PORT is replaced; any other listener there is an error
serve: render
	pids=$$(lsof -nP -t -iTCP:$(PORT) -sTCP:LISTEN 2>/dev/null); \
	for pid in $$pids; do \
	  if ps -o command= -p $$pid | grep -q mkdocs; then \
	    echo "tkt docs: stopping mkdocs $$pid on port $(PORT)"; kill $$pid; \
	  else \
	    echo "tkt docs: port $(PORT) is held by $$(ps -o command= -p $$pid); set PORT=" >&2; exit 1; \
	  fi; \
	done; \
	for i in $$(seq 1 25); do lsof -nP -t -iTCP:$(PORT) -sTCP:LISTEN >/dev/null 2>&1 || break; sleep 0.2; done
	$(MKDOCS) serve --open --dev-addr 127.0.0.1:$(PORT)

# publishes site/ to the gh-pages branch of the origin remote
deploy: build
	$(MKDOCS) gh-deploy --no-history

clean:
	rm -rf $(STAGE) $(SITE)
