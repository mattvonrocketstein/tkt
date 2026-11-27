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

serve: render
	$(MKDOCS) serve --dev-addr 127.0.0.1:$(PORT)

# publishes site/ to the gh-pages branch of the origin remote
deploy: build
	$(MKDOCS) gh-deploy --no-history

clean:
	rm -rf $(STAGE) $(SITE)
