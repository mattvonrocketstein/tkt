PREFIX ?= $(HOME)/.local
BINDIR ?= $(PREFIX)/bin
PYTHON ?= python3
VENV ?= .venv
# the tkt the suite runs: omnibus (default) or slim, e.g. make test.integration platform=slim
platform ?=
PYTEST = $(VENV)/bin/pytest -q $(if $(platform),--platform=$(platform))
DOCS_REPO ?= mattvonrocketstein/tkt
DOCS_PORT ?= 6419

VERSION ?=

# plugin web assets fetched by make deps rather than tracked: each pinned by version and sha384, into a gitignored vendor folder
JEDISON_VERSION := 1.31.1
JEDISON_SHA384  := debf14be801df4c78d728060d6888897fb244788bd8be310aa6b7371ce689f8e45de4925d99edf81f75da867d08d0909
JEDISON_URL     := https://cdn.jsdelivr.net/npm/jedison@$(JEDISON_VERSION)
JEDISON_DIR     := plugins/plugman/web/vendor/jedison
JEDISON_JS      := $(JEDISON_DIR)/jedison.umd.js

.PHONY: build clean clean.docker init test test.unit test.integration test.system test.system.linux test.linux test.smokenorm normalize normalize.check markdown.norm markdown.norm.check stamp deps deps.react deps.dragology deps.gamja deps.easymde deps.graph install install.slim slim.docker slim.smoke docs docs.site docs.pages docs.init docs.gallery docs.release docs.release.preflight docs.release.watch docs.serve serve omni omni.% gamja.% openwiki.graph.schema
.SILENT:
.DEFAULT_GOAL := build

build:
	@# build makes the omnibus, omni/tkt: one file with tkt, fossil, jq and bash inside; it redoes only what is out of date
	$(MAKE) -C omni build

stamp:
	@# stamp writes a release's version into the script, which ships as a release asset; the Release workflow runs it on its own checkout, never on the repository
	[ -n "$(VERSION)" ] || { echo "tkt: stamp needs VERSION=X.Y.Z" >&2; exit 1; }
	perl -pi -e 's/^TKT_VERSION=.*/TKT_VERSION=$(VERSION)/' src/libtkt/tkt
	perl -pi -e 's/^version = .*/version = "$(VERSION)"/' pyproject.toml
	[ "$$(bash ./tkt --version)" = "tkt $(VERSION)" ] || { echo "tkt: the script does not report $(VERSION) after stamping" >&2; exit 1; }

deps: $(JEDISON_JS) deps.gamja deps.easymde deps.graph

deps.easymde:
	@# the easymde plugin's vendored editor, which its own Makefile fetches
	$(MAKE) -C plugins/easymde vendor

deps.graph:
	@# the graph plugin's vendored force-graph, which its own Makefile fetches
	$(MAKE) -C plugins/graph vendor

deps.gamja:
	@# the ui plugin's gamja, built from src/gamja
	$(MAKE) -C src/gamja build

gamja.%:
	@# every target of src/gamja/Makefile, reached as gamja.<target>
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

# openwiki's graph json as a json schema, made from the typescript types in the pinned image; tracked, and made only when missing
OPENWIKI_VERSION := $(shell jq -r .version plugins/openwiki/tkt.json)
OPENWIKI_GRAPH_SCHEMA := plugins/openwiki/schema/graph-$(OPENWIKI_VERSION).schema.json

openwiki.graph.schema: $(OPENWIKI_GRAPH_SCHEMA)

$(OPENWIKI_GRAPH_SCHEMA):
	docker image inspect tkt-openwiki/cli:$(OPENWIKI_VERSION) >/dev/null 2>&1 || { echo "tkt: no image tkt-openwiki/cli:$(OPENWIKI_VERSION); run tkt openwiki init" >&2; exit 1; }
	mkdir -p $(@D)
	docker run --rm -e NPM_CONFIG_UPDATE_NOTIFIER=false --entrypoint sh tkt-openwiki/cli:$(OPENWIKI_VERSION) -c \
	  'cd "$$(npm root -g)/openwiki" && npx -y --loglevel=error ts-json-schema-generator@2 --path dist/visualize/graph-types.d.ts --type WikiGraph --no-type-check --id openwiki-graph-$(OPENWIKI_VERSION)' > $@.tmp
	jq . $@.tmp > $@ && rm -f $@.tmp
	echo "tkt: wrote $@ from openwiki $(OPENWIKI_VERSION)"

clean: clean.docker
	$(MAKE) -C omni clean
	rm -rf .pytest_cache
	find . -name __pycache__ -type d -prune -not -path './$(VENV)/*' -exec rm -rf {} +

clean.docker:
	@# every tkt docker network but this checkout's own tracker's; one in use is kept
	command -v docker >/dev/null || exit 0; \
	docker network ls --filter label=tkt.db --format '{{.Name}}	{{.Label "tkt.db"}}' | \
	while IFS='	' read -r name db; do \
	  case "$$db" in "$(CURDIR)"/*) continue ;; esac; \
	  docker network rm "$$name" >/dev/null 2>&1 && echo "tkt: removed docker network $$name" || true; \
	done

init: $(VENV)/bin/pytest

$(VENV)/bin/pytest:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet -e '.[test]'
	echo "tkt: test env ready in $(VENV)"

test: init
	$(MAKE) -C omni smoke
	$(PYTEST) tests/

test.unit: init
	@# the suite by level, each the tests of one marker in pyproject.toml; test runs every level in one pass
	$(PYTEST) -m unit tests/

test.integration: init
	$(PYTEST) -m integration tests/

test.system: init
	$(PYTEST) -m system tests/

test.system.linux:
	@# the system tier in privileged ubuntu:24.04 with its own docker, on this tree's omni/tkt
	WITH_DOCKER=1 bash tools/linux-suite/run.sh -m system $(if $(platform),--platform=$(platform)) tests/

test.linux:
	@# the whole suite as the Dev workflow runs it, both passes, in privileged ubuntu:24.04 with its own docker, on this tree's omni/tkt
	WITH_DOCKER=1 bash tools/linux-suite/run.sh

test.smoke: init
	@# the omnibus's own smoke, then the smoke tests against whichever tkt is under test
	$(MAKE) -C omni smoke
	$(PYTEST) -m smoke tests/

NORMALIZE_PY   ?= src/libtkt plugins tests docs/tools omni/src
NORMALIZE_JSON ?= plugins .tkt/tkt.json

# the json files written by hand: none in a folder that is fetched, built or thrown away, and no lock file
JSON_FILES = find $(NORMALIZE_JSON) \( -name node_modules -o -name vendor -o -name build -o -name scratch -o -name site \) -prune \
  -o -name '*.json' ! -name package-lock.json -print | sort

# ruff and mdformat, at the versions the format group of pyproject.toml pins
$(VENV)/bin/ruff $(VENV)/bin/mdformat: | $(VENV)/bin/pytest
	$(VENV)/bin/pip install --quiet -e '.[format]'

normalize: $(VENV)/bin/ruff
	@# normalize formats every python file with the venv's own ruff, never the host's, and pretty-prints every json file with jq
	$(VENV)/bin/ruff format $(NORMALIZE_PY)
	$(JSON_FILES) | { bad=0; while read -r f; do \
	    if jq . "$$f" > "$$f.tmp"; then \
	      if cmp -s "$$f.tmp" "$$f"; then rm -f "$$f.tmp"; else mv "$$f.tmp" "$$f"; echo "reformatted $$f"; fi; \
	    else rm -f "$$f.tmp"; echo "tkt: not json: $$f" >&2; bad=1; fi; \
	  done; exit $$bad; }

normalize.check: $(VENV)/bin/ruff
	@# normalize.check changes nothing, and fails when normalize would change a file
	$(VENV)/bin/ruff format --check $(NORMALIZE_PY)
	$(JSON_FILES) | { bad=0; while read -r f; do \
	    jq . "$$f" 2>/dev/null | cmp -s - "$$f" || { echo "would reformat $$f"; bad=1; }; \
	  done; exit $$bad; }

norm: normalize
	@# norm is short for normalize

NORMALIZE_MD   ?= README.md $(wildcard plugins/*/README.md)

markdown.norm: $(VENV)/bin/mdformat
	@# markdown.norm formats the markdown pages make docs writes, with the venv's own mdformat
	$(VENV)/bin/mdformat $(NORMALIZE_MD)

markdown.norm.check: $(VENV)/bin/mdformat
	@# markdown.norm.check changes nothing, and fails when markdown.norm would change a page
	$(VENV)/bin/mdformat --check $(NORMALIZE_MD)

# puts its first argument on the host as tkt in the bin folder, and names what it put there by its second
define install.to
	install -d "$(BINDIR)"
	install -m 0755 "$(1)" "$(BINDIR)/tkt"
	echo "tkt: installed $(BINDIR)/tkt, $(2)"
	case ":$$PATH:" in \
	  *":$(BINDIR):"*) ;; \
	  *) echo "tkt: warning: $(BINDIR) is not on PATH. Add it in your shell profile:"; \
	     echo "  export PATH=\"$(BINDIR):\$$PATH\""; \
	     echo "or install system-wide instead:"; \
	     echo "  sudo make $@ PREFIX=/usr/local" ;; \
	esac
endef

install: build
	@# install puts the omnibus on the host, building first whatever is out of date
	$(call install.to,omni/tkt,the omnibus)

install.slim:
	@# install.slim puts the script alone on the host, for one that has fossil, jq and bash of its own
	$(call install.to,tkt,the script alone)
	echo "tkt: warning: install tkt script without tkt lib, see docs/distro.md for details"

slim.docker:
	@# slim.docker builds the slim image from slim.Dockerfile for this platform, tagged tkt-slim:smoke
	docker buildx build --load -f slim.Dockerfile -t tkt-slim:smoke src/libtkt

slim.smoke: slim.docker
	@# slim.smoke runs the slim image against a scratch tracker, the same round trip as omni's smoke.docker
	t=$$(mktemp -d) && trap 'rm -rf "$$t"' EXIT; \
	  run() { docker run --rm -i --user "$$(id -u):$$(id -g)" -e HOME=/tmp -e USER=tkt -v "$$t:/work" tkt-slim:smoke "$$@"; }; \
	  [ "$$(run --version </dev/null)" = "$$(bash ./tkt --version)" ] \
	  && run init </dev/null >/dev/null \
	  && echo body | run new title=smoke >/dev/null \
	  && run list </dev/null | grep -q smoke

# phony, or make would see the docs/ directory and call it up to date
docs: docs.init
	$(MAKE) -j2 docs.site docs.pages

# the site and the GitHub pages share no files, so make docs builds them side by side
docs.site:
	$(MAKE) -C docs build

docs.pages:
	$(MAKE) -C docs readme
	$(MAKE) markdown.norm

docs.init:
	$(MAKE) -C docs init

docs.gallery:
	@# the screenshots in docs/img/shots; only=prefix shoots just those names
	docs/tools/gallery.py $(if $(only),--only=$(only))

DOCS_REMOTE ?= origin
docs.branch = $$(git branch --show-current)

docs.release: docs.release.preflight
	@# publish the docs from the current branch: push it, start the Docs workflow on it by hand, and watch that run
	git push $(DOCS_REMOTE) HEAD:refs/heads/$(docs.branch)
	gh workflow run docs.yml --ref $(docs.branch)
	echo "tkt: started the Docs workflow on $(docs.branch)" >&2
	$(MAKE) docs.release.watch

docs.release.preflight:
	@# the branch is named, the tree is committed, gh is on PATH, and the site builds here as strictly as it will there
	[ -n "$(docs.branch)" ] || { echo "tkt: a detached head has no branch to release docs from" >&2; exit 1; }
	[ -z "$$(git status --porcelain --untracked-files=no)" ] \
	  || { git status --short --untracked-files=no >&2; echo "tkt: the working tree has uncommitted changes" >&2; exit 1; }
	command -v gh >/dev/null || { echo "tkt: docs.release starts the workflow through gh, and gh is not on PATH" >&2; exit 1; }
	$(MAKE) -C docs build
	echo "tkt: docs preflight ok, $(docs.branch) is committed and builds" >&2

docs.release.watch:
	@# stream the manual Docs run for the head commit to completion; rerun this alone to reattach
	sha=$$(git rev-parse HEAD); rid=; for i in $$(seq 1 30); do \
	  rid=$$(gh run list --workflow docs.yml --event workflow_dispatch --commit $$sha --limit 1 --json databaseId --jq '.[0].databaseId'); \
	  [ -z "$$rid" ] || break; sleep 5; \
	done; \
	[ -n "$$rid" ] || { echo "tkt: no Docs run found for $$sha" >&2; exit 1; }; \
	echo "tkt: streaming run $$rid" >&2; gh run watch "$$rid" --exit-status

serve:
	@# the mkdocs site, live, from docs/Makefile
	$(MAKE) -C docs serve

docs.serve:
	command -v gh >/dev/null || { echo "tkt: docs.serve renders through gh api, and gh is not on PATH" >&2; exit 1; }
	echo "tkt: serving docs at http://localhost:$(DOCS_PORT)/" >&2
	$(PYTHON) docs/tools/preview.py $(DOCS_REPO) $(DOCS_PORT)

omni: build
	@# the omnibus by its own name, the same as build

omni.%:
	@# every target of omni/Makefile, reached as omni.<target>
	$(MAKE) -C omni $*
