# EasyMDE's built editor and CodeMirror 5 with its modes, from their npm packages, each file pinned by version and sha384, served from the plugin's web folder
EASYMDE_VERSION    := 2.21.0
EASYMDE_JS_SHA384  := 99333abf3cbefd4887acc04294d19588cf6a12fd3fdba8821aaa492a14b37678ebc5b2a33b7be44fadae8d743c0798af
EASYMDE_CSS_SHA384 := 6682d8bf74be02c657fb385b3750f5f963e973c7fe0e62dfc5f830faa9f436af3024f3984105c45b966b461706a33946
EASYMDE_LIC_SHA384 := 139d699b6b42bf0ff017e01ebb5b37e065247245dbdc514e339a55935108cb649a8d6b628d7c4fa6a51c0af235b642f7
EASYMDE_URL        := https://cdn.jsdelivr.net/npm/easymde@$(EASYMDE_VERSION)
EASYMDE_DIR        := web/vendor/easymde
EASYMDE_JS         := $(EASYMDE_DIR)/easymde.min.js

CM_VERSION := 5.65.18
CM_URL     := https://cdn.jsdelivr.net/npm/codemirror@$(CM_VERSION)
CM_DIR     := web/vendor/codemirror
CM_JS      := $(CM_DIR)/codemirror.js
# each file of the package as path=sha384
CM_FILES := \
  lib/codemirror.js=3178fdbb0a8ce488d1a5ade2c6ffccf28d26ffc812bda2fe8476696473914b1b298ab7b6eacc950b9b9ec783565304cb \
  lib/codemirror.css=6ec68086f75db993c0c146fb4512d1bc382d12d3ac820ae08e4aff1233ced62fef7688be0e674b686efd50eb7a339843 \
  LICENSE=cf71a3de2f8f6dc16a7f06f2758d4239d878ceabcbc768bf5409147b8757a5fab93dc4d6bf8bd0e8fdb6b374690067ac \
  mode/python/python.js=1dc564c1d581e15000e39d51bc75ed80780ac741ef997298e69d6c3811c82b52299192780a73b31942da857a84cdc197 \
  mode/shell/shell.js=973f4b58a8057b0f7ccf70f107ba21c68b506f3d28bd53f6b6838e71c9f446b7d3f460aab17ba7563dc9f7aa02e8fb0f \
  mode/javascript/javascript.js=50405c1b906db3f36690ef14705f89ab9a8b6fb675495b33eba6ef76cef7a05f3f23aa77dd81aede5f5b800b36ee7363 \
  mode/css/css.js=643e02d6886bb9c64e7cfefe8d04ae0442c808eed9ef70850f9b2d6e389cd43dc36d993cf26aa3dcab118d29a5fcd08a \
  mode/xml/xml.js=297ffe2dd616af725c29f4fb1cae790c2de83d52709c94b29a96f5aa83b5e2cc550ed0c883ec473d52e5b6a2446e2b48 \
  mode/htmlmixed/htmlmixed.js=d0c1ff3740df58f21b0970def48eed98bc3476c27880a4148a3c02729693806c6b4d3af2a6c27010e3aa8b9ca191088a \
  mode/yaml/yaml.js=65985d429e760f5fcb915fd83bb5ceae72140cb439229c1f5138008259cc39f2d5624d37472186fb602fead4f3f2a86a \
  mode/sql/sql.js=e66674c2019a76aeb68b0aed22e87375faa4cf1eaf567c1a89dbe650db123ca1d55c5e83d63ac204f06aa340124cc3bb \
  mode/toml/toml.js=df2a7dc3fc68a0adf6e3a410187811cb7fb119d6cdffcd7b5e8f66078ff049719983fea49ee931ed6f31edd48ffd2aab \
  mode/go/go.js=5ee99ad80e15c8cadadca51eabdc2acc3baa7a6600e37ca3cc00f9052fd395a6837c39ca5d7c8928815e565bf1ff4327 \
  mode/clike/clike.js=b712f8931afcd3661b01a2f2deeac6708105900ede23be0154467ff360fa955727fc5ae3deda8aafb206c7bd8b49a8ce

.PHONY: vendor clean
.SILENT:

vendor: $(EASYMDE_JS) $(CM_JS)

# fetch: url, file, sha384, folder; a file of a package into the folder's part folder, refused unless it matches its sha384
define fetch
	curl -fsSL "$(1)/$(2)" -o "$(4).part/$(notdir $(2))"
	[ "$$(shasum -a 384 "$(4).part/$(notdir $(2))" | cut -d' ' -f1)" = "$(3)" ] \
	  || { rm -rf "$(4).part"; echo "tkt: $(1)/$(2) does not match its pinned sha384" >&2; exit 1; }
endef

$(EASYMDE_JS):
	rm -rf "$(EASYMDE_DIR).part" && mkdir -p "$(EASYMDE_DIR).part"
	$(call fetch,$(EASYMDE_URL),dist/easymde.min.js,$(EASYMDE_JS_SHA384),$(EASYMDE_DIR))
	$(call fetch,$(EASYMDE_URL),dist/easymde.min.css,$(EASYMDE_CSS_SHA384),$(EASYMDE_DIR))
	$(call fetch,$(EASYMDE_URL),LICENSE,$(EASYMDE_LIC_SHA384),$(EASYMDE_DIR))
	rm -rf "$(EASYMDE_DIR)" && mv "$(EASYMDE_DIR).part" "$(EASYMDE_DIR)"
	echo "tkt: vendored easymde $(EASYMDE_VERSION) into plugins/easymde/$(EASYMDE_DIR)"

$(CM_JS):
	rm -rf "$(CM_DIR).part" && mkdir -p "$(CM_DIR).part"
	for f in $(CM_FILES); do \
	  p="$${f%%=*}" sum="$${f#*=}" out="$(CM_DIR).part/$$(basename "$${f%%=*}")"; \
	  curl -fsSL "$(CM_URL)/$$p" -o "$$out" && [ "$$(shasum -a 384 "$$out" | cut -d' ' -f1)" = "$$sum" ] \
	    || { rm -rf "$(CM_DIR).part"; echo "tkt: $(CM_URL)/$$p does not match its pinned sha384" >&2; exit 1; }; \
	done
	rm -rf "$(CM_DIR)" && mv "$(CM_DIR).part" "$(CM_DIR)"
	echo "tkt: vendored codemirror $(CM_VERSION) into plugins/easymde/$(CM_DIR)"

clean:
	rm -rf "$(EASYMDE_DIR)" "$(EASYMDE_DIR).part" "$(CM_DIR)" "$(CM_DIR).part"
