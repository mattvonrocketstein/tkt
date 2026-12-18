# force-graph's built script from its npm package, pinned by version and sha384, served from the plugin's web folder
FORCE_GRAPH_VERSION    := 1.49.5
FORCE_GRAPH_JS_SHA384  := 43b7290c64488cb6f4748cc73a5fdc09c3f930cea2c647a4614fccfd8e2c854aa1ee1d8882dc0063b728a31fcf074fd2
FORCE_GRAPH_LIC_SHA384 := 912fdd2e86034a6d3ee63db8e6e5d1e91ba2f755b163d57cd3cdcf9f4cafa1e780f2756f9e30340c5198efbfd691f746
FORCE_GRAPH_URL        := https://cdn.jsdelivr.net/npm/force-graph@$(FORCE_GRAPH_VERSION)
VENDOR                 := web/vendor
FORCE_GRAPH_JS         := $(VENDOR)/force-graph.min.js

.PHONY: vendor clean
.SILENT:

vendor: $(FORCE_GRAPH_JS)

# fetch: a file of the package to a path, refused unless it matches its sha384
define fetch
	curl -fsSL "$(FORCE_GRAPH_URL)/$(1)" -o "$(2).part"
	[ "$$(shasum -a 384 "$(2).part" | cut -d' ' -f1)" = "$(3)" ] \
	  || { rm -f "$(2).part"; echo "tkt: force-graph $(FORCE_GRAPH_VERSION) $(1) does not match its pinned sha384" >&2; exit 1; }
	mv "$(2).part" "$(2)"
endef

$(FORCE_GRAPH_JS):
	mkdir -p "$(VENDOR)"
	$(call fetch,LICENSE,$@.LICENSE,$(FORCE_GRAPH_LIC_SHA384))
	$(call fetch,dist/force-graph.min.js,$@,$(FORCE_GRAPH_JS_SHA384))
	echo "tkt: vendored force-graph $(FORCE_GRAPH_VERSION) into plugins/graph/$@"

clean:
	rm -f "$(FORCE_GRAPH_JS)" "$(FORCE_GRAPH_JS).LICENSE" "$(FORCE_GRAPH_JS).part" "$(FORCE_GRAPH_JS).LICENSE.part"
