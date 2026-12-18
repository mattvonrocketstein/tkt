# gamja, the ui plugin's console and irc client: the pinned release, our patches in order, built into the plugin's gitignored vendor folder
GAMJA_VERSION := v1.0.0-beta.11
GAMJA_SHA256  := 6c252f91f155d3bd67967fe45172c714e5905ff8f25c2bc82cc0048f5ef92be0
GAMJA_URL     := https://codeberg.org/emersion/gamja/archive/$(GAMJA_VERSION).tar.gz

HERE    := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))
BUILD   := $(HERE)build
TARBALL := $(BUILD)/gamja-$(GAMJA_VERSION).tar.gz
SRC     := $(BUILD)/src
PATCHES := $(sort $(wildcard $(HERE)patches/*.patch))
OUT     ?= $(abspath $(HERE)../../plugins/ui/web/vendor/gamja)
# tkt's styles and theme in gamja's head, so its first paint already has them; head.js goes after the module so its fetch does not hold up gamja's
TKT_CSS := <link id="tkt-ui-css" rel="stylesheet" href="../../ui.css"><link id="tkt-gamja-css" rel="stylesheet" href="../../gamja.css">
TKT_JS  := <script src="../../head.js"></script>

.PHONY: deps build clean
.SILENT:
.DEFAULT_GOAL := build

deps: $(TARBALL)

$(TARBALL):
	mkdir -p $(BUILD)
	curl -fsSL "$(GAMJA_URL)" -o "$@.part"
	[ "$$(shasum -a 256 "$@.part" | cut -d' ' -f1)" = "$(GAMJA_SHA256)" ] \
	  || { rm -f "$@.part"; echo "gamja: $(GAMJA_VERSION) does not match its pinned sha256" >&2; exit 1; }
	mv "$@.part" "$@"
	echo "gamja: fetched $(GAMJA_VERSION)"

build: $(OUT)/index.html

# a fresh tree each time, so a patch that no longer applies fails here, never half applied
$(OUT)/index.html: $(TARBALL) $(PATCHES) $(HERE)Makefile
	rm -rf $(SRC) && mkdir -p $(SRC)
	tar -xzf $(TARBALL) -C $(SRC) --strip-components=1
	for p in $(PATCHES); do patch -d $(SRC) -p1 --forward --quiet -i "$$p" \
	  || { echo "gamja: $$(basename "$$p") does not apply to $(GAMJA_VERSION)" >&2; exit 1; }; done
	cd $(SRC) && npm ci --no-audit --no-fund --silent && npm run build --silent
	rm -rf $(OUT) && mkdir -p $(OUT)
	cp -R $(SRC)/dist/. $(OUT)/
	@# a console's side may frame a page of this site, as a job's log frames its trace
	sed -e 's|<script type="module"[^>]*></script>|$(TKT_CSS)&$(TKT_JS)|' -e "s|frame-src 'none'|frame-src 'self'|" $(SRC)/dist/index.html > $(OUT)/index.html
	cp $(SRC)/LICENSE $(OUT)/LICENSE
	printf 'gamja %s from %s, with the patches in src/gamja/patches\n' "$(GAMJA_VERSION)" "$(GAMJA_URL)" > $(OUT)/SOURCE
	echo "gamja: built $(GAMJA_VERSION) with $(words $(PATCHES)) patch(es) into $(OUT)"

clean:
	rm -rf $(BUILD)
