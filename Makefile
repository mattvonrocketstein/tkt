PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin
PYTHON ?= python3
VENV ?= .venv
DOCS_PAGES ?= README.md $(wildcard docs/*.md)
DOCS_IMG ?= docs/img/hdr
DOCS_REPO ?= mattvonrocketstein/tkt
DOCS_PORT ?= 6419
# run on the docs venv's python, which has the docs group of pyproject.toml
MDHEADERS = docs/$(VENV)/bin/python docs/tools/mdheaders.py --img $(DOCS_IMG)

VERSION ?=

# plugin web assets fetched by make deps rather than tracked: each pinned by version and sha384, into a gitignored vendor folder
JEDISON_VERSION := 1.31.1
JEDISON_SHA384  := debf14be801df4c78d728060d6888897fb244788bd8be310aa6b7371ce689f8e45de4925d99edf81f75da867d08d0909
JEDISON_URL     := https://cdn.jsdelivr.net/npm/jedison@$(JEDISON_VERSION)
JEDISON_DIR     := plugins/plugman/web/vendor/jedison
JEDISON_JS      := $(JEDISON_DIR)/jedison.umd.js

.PHONY: build clean init test test.unit test.integration test.smoke normnormalize normalize.check markdown.norm markdown.norm.check stamp deps deps.react deps.dragology deps.gamja install install.slim docs docs.init docs.headers docs.check docs.test docs.release docs.release.preflight docs.release.watch docs.serve serve omni omni.% gamja.%
.SILENT:
.DEFAULT_GOAL := build

# build makes the omnibus, omni/tkt: one file with tkt, fossil, jq and bash inside; it redoes only what is out of date
build:
	$(MAKE) -C omni build

# stamp writes a release's version into the script, which ships as a release asset; the Release workflow runs it on its own checkout, never on the repository
stamp:
	[ -n "$(VERSION)" ] || { echo "tkt: stamp needs VERSION=X.Y.Z" >&2; exit 1; }
	perl -pi -e 's/^TKT_VERSION=.*/TKT_VERSION=$(VERSION)/' src/libtkt/tkt
	perl -pi -e 's/^version = .*/version = "$(VERSION)"/' pyproject.toml
	[ "$$(bash ./tkt version)" = "tkt $(VERSION)" ] || { echo "tkt: the script does not report $(VERSION) after stamping" >&2; exit 1; }

deps: $(JEDISON_JS) deps.gamja

# the ui plugin's gamja, built from src/gamja; every target of src/gamja/Makefile is reached as gamja.<target>
deps.gamja:
	$(MAKE) -C src/gamja build

gamja.%:
	$(MAKE) -C src/gamja $*

$(JEDISON_JS):
	mkdir -p $(JEDISON_DIR)
	curl -fsSL "$(JEDISON_URL)/dist/umd/jedison.umd.js" -o "$@.part"
	[ "$$(shasum -a 384 "$@.part" | cut -d' ' -f1)" = "$(JEDISON_SHA384)" ] \
	  || { rm -f "$@.part"; echo "tkt: jedison $(JEDISON_VERSION) does not match its pinned sha384" >&2; exit 1; }
	curl -fsSL "$(JEDISON_URL)/LICENSE" -o "$(JEDISON_DIR)/LICENSE"
	mv "$@.part" "$@"
	echo "tkt: vendored jedison $(JEDISON_VERSION) into $(JEDISON_DIR)"

# the one react every plugin shares, bundled with htm into the ui plugin, which loads it only on pages that ask for it
UI_REACT_SRC := plugins/ui/react
UI_REACT_JS  := plugins/ui/web/vendor/react/react.js

deps.react: $(UI_REACT_JS)

$(UI_REACT_JS): $(UI_REACT_SRC)/package-lock.json $(UI_REACT_SRC)/entry.js
	cd $(UI_REACT_SRC) && npm ci --ignore-scripts --no-audit --no-fund --silent
	$(UI_REACT_SRC)/node_modules/.bin/esbuild $(UI_REACT_SRC)/entry.js --bundle --minify --format=iife \
	  --global-name=TktReact --define:process.env.NODE_ENV='"production"' --legal-comments=eof --log-level=warning --outfile=$@
	echo "tkt: bundled react into $@"

# spike, opt-in: dragology bundled for the kanban board, its react imports pointed at shims that read the ui plugin's copy
DRAGOLOGY_SRC := plugins/kanban/dragology
DRAGOLOGY_JS  := plugins/kanban/web/vendor/dragology/dragology.js

deps.dragology: $(DRAGOLOGY_JS) $(UI_REACT_JS)

$(DRAGOLOGY_JS): $(DRAGOLOGY_SRC)/package-lock.json $(DRAGOLOGY_SRC)/entry.js $(wildcard $(DRAGOLOGY_SRC)/shims/*.js)
	cd $(DRAGOLOGY_SRC) && npm ci --ignore-scripts --no-audit --no-fund --silent
	$(DRAGOLOGY_SRC)/node_modules/.bin/esbuild $(DRAGOLOGY_SRC)/entry.js --bundle --minify --format=iife \
	  --alias:react=./$(DRAGOLOGY_SRC)/shims/react.js --alias:react-dom=./$(DRAGOLOGY_SRC)/shims/react-dom.js \
	  --alias:react/jsx-runtime=./$(DRAGOLOGY_SRC)/shims/jsx-runtime.js \
	  --global-name=Dragology --define:process.env.NODE_ENV='"production"' --legal-comments=eof --log-level=warning --outfile=$@
	echo "tkt: bundled dragology into $@"

clean:
	$(MAKE) -C omni clean
	rm -rf .pytest_cache
	find . -name __pycache__ -type d -prune -not -path './$(VENV)/*' -exec rm -rf {} +

init: $(VENV)/bin/pytest

$(VENV)/bin/pytest:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet -e '.[test]'
	echo "tkt: test env ready in $(VENV)"

test: init
	$(MAKE) -C omni smoke
	$(VENV)/bin/pytest -q tests/

# the suite by level, each the tests of one marker in pyproject.toml; test runs every level in one pass
test.unit: init
	$(VENV)/bin/pytest -q -m unit tests/

test.integration: init
	$(VENV)/bin/pytest -q -m integration tests/

# the omnibus's own smoke, then the smoke tests against whichever tkt is under test
test.smoke: init
	$(MAKE) -C omni smoke
	$(VENV)/bin/pytest -q -m smoke tests/

# normalize formats every python file with the venv's own ruff, never the host's, and pretty-prints every json file with jq
NORMALIZE_PY   ?= src/libtkt plugins tests docs/tools omni/src
NORMALIZE_JSON ?= plugins .tkt/tkt.json

# the json files written by hand: none in a folder that is fetched, built or thrown away, and no lock file
JSON_FILES = find $(NORMALIZE_JSON) \( -name node_modules -o -name vendor -o -name build -o -name scratch -o -name site \) -prune \
  -o -name '*.json' ! -name package-lock.json -print | sort

# ruff and mdformat, at the versions the format group of pyproject.toml pins
$(VENV)/bin/ruff $(VENV)/bin/mdformat: | $(VENV)/bin/pytest
	$(VENV)/bin/pip install --quiet -e '.[format]'

normalize: $(VENV)/bin/ruff
	$(VENV)/bin/ruff format $(NORMALIZE_PY)
	$(JSON_FILES) | { bad=0; while read -r f; do \
	    if jq . "$$f" > "$$f.tmp"; then \
	      if cmp -s "$$f.tmp" "$$f"; then rm -f "$$f.tmp"; else mv "$$f.tmp" "$$f"; echo "reformatted $$f"; fi; \
	    else rm -f "$$f.tmp"; echo "tkt: not json: $$f" >&2; bad=1; fi; \
	  done; exit $$bad; }

# normalize.check changes nothing, and fails when normalize would change a file
normalize.check: $(VENV)/bin/ruff
	$(VENV)/bin/ruff format --check $(NORMALIZE_PY)
	$(JSON_FILES) | { bad=0; while read -r f; do \
	    jq . "$$f" 2>/dev/null | cmp -s - "$$f" || { echo "would reformat $$f"; bad=1; }; \
	  done; exit $$bad; }

norm: normalize

# markdown.norm formats the markdown pages make docs writes, with the venv's own mdformat
NORMALIZE_MD   ?= README.md $(wildcard plugins/*/README.md)

markdown.norm: $(VENV)/bin/mdformat
	$(VENV)/bin/mdformat $(NORMALIZE_MD)

# markdown.norm.check changes nothing, and fails when markdown.norm would change a page
markdown.norm.check: $(VENV)/bin/mdformat
	$(VENV)/bin/mdformat --check $(NORMALIZE_MD)

# install puts the omnibus on the host, building first whatever is out of date
install: build
install: installed := omni/tkt
install: what := the omnibus
# install.slim puts the script alone there, for a host that has fossil, jq and bash of its own
install.slim: installed := tkt
install.slim: what := the script alone

install install.slim:
	install -d "$(BINDIR)"
	install -m 0755 "$(installed)" "$(BINDIR)/tkt"
	echo "tkt: installed $(BINDIR)/tkt, $(what)"
	[ "$@" != install.slim ] || echo "tkt: warning: install tkt script without tkt lib, see docs/distro.md for details"
	case ":$$PATH:" in \
	  *":$(BINDIR):"*) ;; \
	  *) echo "tkt: warning: $(BINDIR) is not on PATH. Add it in your shell profile:"; \
	     echo "  export PATH=\"$(BINDIR):\$$PATH\""; \
	     echo "or install system-wide instead:"; \
	     echo "  sudo make $@ PREFIX=/usr/local" ;; \
	esac

# phony, or make would see the docs/ directory and call it up to date
docs:
	$(MAKE) -C docs readme
	$(MAKE) docs.headers
	$(MAKE) -C docs build
	$(MAKE) markdown.norm

docs.init:
	$(MAKE) -C docs init

docs.headers: docs.init
	$(MDHEADERS) $(DOCS_PAGES)

docs.check: docs.init
	$(MDHEADERS) --check $(DOCS_PAGES) \
	  || { echo "tkt: a docs header is out of date, run make docs.headers" >&2; exit 1; }

docs.test: init
	$(VENV)/bin/pytest -q -p no:cacheprovider docs/tools

# publish the docs from the current branch: push it, start the Docs workflow on it by hand, and watch that run
DOCS_REMOTE ?= origin
docs.branch = $$(git branch --show-current)

docs.release: docs.release.preflight
	git push $(DOCS_REMOTE) HEAD:refs/heads/$(docs.branch)
	gh workflow run docs.yml --ref $(docs.branch)
	echo "tkt: started the Docs workflow on $(docs.branch)" >&2
	$(MAKE) docs.release.watch

# the branch is named, the tree is committed, gh is on PATH, and the site builds here as strictly as it will there
docs.release.preflight: docs.test docs.check
	[ -n "$(docs.branch)" ] || { echo "tkt: a detached head has no branch to release docs from" >&2; exit 1; }
	[ -z "$$(git status --porcelain --untracked-files=no)" ] \
	  || { git status --short --untracked-files=no >&2; echo "tkt: the working tree has uncommitted changes" >&2; exit 1; }
	command -v gh >/dev/null || { echo "tkt: docs.release starts the workflow through gh, and gh is not on PATH" >&2; exit 1; }
	$(MAKE) -C docs build
	echo "tkt: docs preflight ok, $(docs.branch) is committed and builds" >&2

# stream the manual Docs run for the head commit to completion; rerun this alone to reattach
docs.release.watch:
	sha=$$(git rev-parse HEAD); rid=; for i in $$(seq 1 30); do \
	  rid=$$(gh run list --workflow docs.yml --event workflow_dispatch --commit $$sha --limit 1 --json databaseId --jq '.[0].databaseId'); \
	  [ -z "$$rid" ] || break; sleep 5; \
	done; \
	[ -n "$$rid" ] || { echo "tkt: no Docs run found for $$sha" >&2; exit 1; }; \
	echo "tkt: streaming run $$rid" >&2; gh run watch "$$rid" --exit-status

# the mkdocs site, live, from docs/Makefile
serve:
	$(MAKE) -C docs serve

docs.serve:
	command -v gh >/dev/null || { echo "tkt: docs.serve renders through gh api, and gh is not on PATH" >&2; exit 1; }
	echo "tkt: serving docs at http://localhost:$(DOCS_PORT)/" >&2
	$(PYTHON) docs/tools/preview.py $(DOCS_REPO) $(DOCS_PORT)

# the omnibus by its own name, the same as build; every target of omni/Makefile is reached as omni.<target>.
omni: build

omni.%:
	$(MAKE) -C omni $*
