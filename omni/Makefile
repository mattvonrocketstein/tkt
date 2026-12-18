# omni: the omnibus distribution of tkt, one actually portable executable -- an amk binary whose payload holds the tkt script, a fossil built with cosmocc, and what tkt ships in .tkt; amk supplies the entry, bash, jq and the tools on PATH.
SHELL := bash
.SHELLFLAGS ?= -euo pipefail -c
MAKEFLAGS = -s -S --warn-undefined-variables
HERE := $(dir $(abspath $(lastword $(MAKEFILE_LIST))))

# The artifact is made from the pinned amk, fetched on first use; amk=amk takes the one on PATH, or the variable may name another file.
amk ?= $(amk.dir)/amk
# The pinned release is the omnibus one, since it carries the python that plugins run on: make amk.pinned fetches it, checks its digest and lands it by the name amk in amk.dir.
amk.version := 0.1.13
amk.sha256  := 35fa7f3fd2c3bd9f9388bc02f844ef44a211a04190b5a7fa07b7ea421684b79e
amk.file    := amk-omnibus-$(amk.version).ape
amk.url     := https://github.com/Robot-Wranglers/ape-make/releases/download/v$(amk.version)/amk-omnibus
amk.dir     := $(HERE)pinned

# Every input is pinned by version and digest; upstream ships no checksum files.
fossil.version := 2.28
fossil.tarball := fossil-src-$(fossil.version).tar.gz
fossil.url     := https://fossil-scm.org/home/tarball/version-$(fossil.version)/$(fossil.tarball)
fossil.sha256  := 84c18824ca227e7602d2408b663c3747f754ad306ed5c73ddab959d6589538a6

# Universal ctags, for the symbolist's definitions, with jansson for its json output.
ctags.version := 6.2.1
ctags.tarball := universal-ctags-$(ctags.version).tar.gz
ctags.url     := https://github.com/universal-ctags/ctags/releases/download/v$(ctags.version)/$(ctags.tarball)
ctags.sha256  := 2c63efe9e0e083dc50e6fdd8c5414781cc8873d8c8940cf553c01870ed962f8c
jansson.version := 2.14
jansson.tarball := jansson-$(jansson.version).tar.gz
jansson.url     := https://github.com/akheron/jansson/releases/download/v$(jansson.version)/$(jansson.tarball)
jansson.sha256  := 5798d010e41cf8d76b66236cfb2f2543c8d082181d16bc3085ab49538d4b9929

cosmocc.version := 4.0.2
cosmocc.zip     := cosmocc-$(cosmocc.version).zip
cosmocc.url     := https://cosmo.zip/pub/cosmocc/$(cosmocc.zip)
cosmocc.mirror  := https://github.com/jart/cosmopolitan/releases/download/$(cosmocc.version)/$(cosmocc.zip)
cosmocc.sha256  := 85b8c37a406d862e656ad4ec14be9f6ce474c1b436b9615e91a55208aced3f44

# Microdot, the web framework python plugins are written on: it goes into the python the binary carries, so no plugin vendors it.
microdot.version := 2.7.0
microdot.wheel   := microdot-$(microdot.version)-py3-none-any.whl
microdot.url     := https://files.pythonhosted.org/packages/8b/87/734a5d5a38bda98b822eeb3abdb2de3449f0782d3d114b2f037986c08629/$(microdot.wheel)
microdot.sha256  := 1e9b7b825372e1ba8ebd4c59b6180e15c71f4b5200ec4bcbf8c9f9b5652db379
# Where amk's python looks for packages, by its path under /zip.
python.site := lib/python3.12/site-packages
# Each bundled plugin's requirements.txt, pinned; the two with native wheels are built from source, pure, since amk's python loads no native code.
python.reqs  = $(HERE)../src/libtkt/requirements.txt $(wildcard $(addsuffix /requirements.txt,$(addprefix $(payload.dir)/,$(payload.plugins))))
# Pip runs on the first python on PATH that can build a wheel; a tracker job's PATH leads with the omnibus's own, which cannot.
PYTHON      ?= $(shell for p in $$(type -ap python3); do "$$p" -c 'import ctypes, pip' 2>/dev/null && { echo "$$p"; break; }; done)
python.pip  := PIP_REQUIRE_VIRTUALENV=0 DISABLE_SQLALCHEMY_CEXT=1 $(PYTHON) -m pip install --quiet --no-compile --no-deps --no-binary sqlalchemy,charset-normalizer

# cosmocc.dir may name an installed copy, which then skips the download; the wrapper finds its helpers beside itself, so PATH points into bin/ and never at a symlink.
cosmocc.dir ?= $(HERE)cosmocc
cosmocc.env  = PATH="$(cosmocc.dir)/bin:$$PATH"
deps.files   = $(HERE)$(fossil.tarball) $(HERE)$(ctags.tarball) $(HERE)$(jansson.tarball) $(if $(filter $(HERE)cosmocc,$(cosmocc.dir)),$(HERE)$(cosmocc.zip)) $(HERE)$(microdot.wheel)

sha256 := $(shell command -v sha256sum 2>/dev/null || echo 'shasum -a 256')
jobs   := $(shell nproc 2>/dev/null || sysctl -n hw.ncpu 2>/dev/null || echo 4)

# Fossil is compiled as released, with no source change; what cosmopolitan lacks comes from a header every file is given.
fossil.src := build/fossil-$(fossil.version)
fossil.include := $(HERE)src/getpass.h
# The bundled zlib, archived by hand: its own makefile leaves an empty libz.a under cosmoar.
zlib.objs := adler32 compress crc32 deflate gzclose gzlib gzread gzwrite infback inffast inflate inftrees trees uncompr zutil
# No openssl yet, so no https sync; json for tkt's machine-readable verbs.
# _COSMO_SOURCE exposes cosmopolitan's extensions, pledge among them, which configure finds and fossil then calls.
fossil.configure := CC=cosmocc BCC=cc CFLAGS='-Os -D_COSMO_SOURCE -include $(fossil.include)' --static --json --with-openssl=none --with-zlib=tree

# ctags and jansson are compiled as released; cosmo's archives need its own ranlib, and the pkg-config stub only answers configure's version check.
jansson.src    := build/jansson-$(jansson.version)
jansson.prefix := $(abspath build/jansson)
ctags.src      := build/ctags-$(ctags.version)
cosmo.autoconf := CC=cosmocc AR=cosmoar RANLIB=cosmoranlib
ctags.configure := $(cosmo.autoconf) CC_FOR_BUILD=cc PKG_CONFIG=$(HERE)src/pkg-config \
  --disable-xml --disable-yaml --disable-seccomp --disable-iconv --disable-pcre2 --enable-tmpdir=/tmp \
  JANSSON_CFLAGS=-I$(jansson.prefix)/include 'JANSSON_LIBS=-L$(jansson.prefix)/lib -ljansson'

# out/ holds the artifact; everything rebuildable stays under build/.
fossil.ape   := build/fossil
ctags.ape    := build/ctags
artifact     := out/tkt
# The payload, by its path under /zip: the entry amk boots, the script and the launcher template under libexec/, fossil under bin/, and under share/tkt/plugins the plugins, which tkt searches in place.
entry.src      := $(HERE)src/entry.sh
launcher.src   := $(HERE)src/launcher.sh
payload.script := $(HERE)../src/libtkt/tkt
# The shared library python plugins import, installed beside microdot in the python the binary carries.
payload.pylib  := $(wildcard $(HERE)../src/libtkt/*.py $(HERE)../src/libtkt/plugins/*.py $(HERE)../src/libtkt/util/*.py $(HERE)../src/libtkt/kinds/*.py) $(HERE)../pyproject.toml
# Run at the python's start, it puts the plugins folders on its import path, so plugins import each other's libraries.
payload.site   := $(HERE)src/sitecustomize.py
# The config every omnibus tracker starts from, the farthest layer, at /zip/tkt.json.
payload.config := $(HERE)src/tkt.json
payload.dir    := $(HERE)../plugins
# A plugin is a folder with an entry in any language tkt runs, or with only a web folder or only its tkt.json, holding everything it owns; one with a dot in its name is set aside and never ships, nor do links, config, jobs or the server pid, which belong to each project.
plugin.entries  := $(foreach kind,main web,$(foreach ext,sh micropy py,$(kind).$(ext))) uvx.py
payload.plugins = $(sort $(foreach e,$(plugin.entries) web/ uvx/ tkt.json,$(foreach p,$(patsubst $(payload.dir)/%/$(e),%,$(wildcard $(payload.dir)/*/$(e))),$(if $(findstring .,$(p)),,$(p)))))
# What a plugin's folder holds for building it, which the binary has no use for.
payload.skip    := node_modules __pycache__
payload.files   = $(entry.src) $(launcher.src) $(payload.script) $(payload.pylib) $(payload.site) $(payload.config) $(HERE)$(microdot.wheel) $(python.reqs) $(shell find $(addprefix $(payload.dir)/,$(payload.plugins)) $(foreach s,$(payload.skip),-name $(s) -prune -o) -type f -print 2>/dev/null)
payload.members := /zip/__main__.sh /zip/tkt.json /zip/libexec/launcher.sh /zip/$(python.site)/libtkt/tkt /zip/$(python.site)/libtkt/__init__.py /zip/$(python.site)/sitecustomize.py /zip/bin/fossil /zip/bin/ctags /zip/$(python.site)/microdot/__init__.py /zip/$(python.site)/sopel/__init__.py /zip/$(python.site)/sqlalchemy/__init__.py
# The deliverable lands beside this Makefile, where a caller can find it without knowing the layout.
deliverable  := tkt

# Progress speaks on stderr under one label, leaving stdout to whatever a target produces.
tty.bold := $(shell test -t 2 && tput bold 2>/dev/null)
tty.dim  := $(shell test -t 2 && tput dim 2>/dev/null)
tty.red  := $(shell test -t 2 && tput setaf 1 2>/dev/null)
tty.off  := $(shell test -t 2 && tput sgr0 2>/dev/null)
log  = printf '$(tty.dim)tkt/omni$(tty.off) $(tty.bold)%s$(tty.off) %s\n' "$(strip $(1))" "$(strip $(2))" >&2
die  = { printf '$(tty.red)tkt/omni $(strip $(1)) failed$(tty.off) %s\n' "$(strip $(2))" >&2; exit 1; }
show = printf '%-8s %-28s %-6s %s\n' '$(strip $(1))' '$(strip $(2))' \
         "$$(du -sh '$(strip $(2))' 2>/dev/null | cut -f1 || echo -)" '$(strip $(3))'

.PHONY: build rebuild deps verify amk amk.pinned toolchain unpack repack smoke build.docker smoke.docker stat clean help
.DEFAULT_GOAL := build

help:
	@# List the targets.
	$(call log, help, usage: make build for the deliverable -- make stat says what is built)
	grep -hE '^[a-z][a-z. ]*:([^=]|$$)' $(HERE)Makefile | cut -d: -f1 | tr ' ' '\n' | sort | tr '\n' ' '; echo

#░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░

build:
	@# The deliverable, doing only what is out of date: inputs fetched and verified, fossil compiled, the payload copied into amk.
	$(MAKE) deps
	$(MAKE) $(deliverable)

rebuild:
	@# The deliverable from nothing: clean, then build -- expect a few minutes.
	$(MAKE) clean
	$(MAKE) build

$(deliverable): $(artifact)
	install -m 0755 $(artifact) $@
	$(call log, build, landed $(HERE)$@)

deps: $(deps.files) verify
	@# Fetch every pinned input that is not already here, then verify all of them.

$(HERE)$(fossil.tarball): url := $(fossil.url)
$(HERE)$(ctags.tarball): url := $(ctags.url)
$(HERE)$(jansson.tarball): url := $(jansson.url)
$(HERE)$(cosmocc.zip): url := $(cosmocc.url) $(cosmocc.mirror)
$(HERE)$(amk.file): url := $(amk.url)
$(HERE)$(microdot.wheel): url := $(microdot.url)
$(deps.files) $(HERE)$(amk.file):
	@# The first url is the home of the input; any after it are mirrors, tried in turn, and verify checks the digest whichever answered.
	$(call log, deps, fetching $(notdir $@) from $(firstword $(url)))
	for u in $(url); do curl -fsSL --connect-timeout 30 --retry 3 --retry-all-errors "$$u" -o "$@.part" && break; \
	  $(call log, deps, $$u did not answer); false; done \
	  || $(call die, deps, could not fetch $(notdir $@) from $(words $(url)) url(s) -- partial file left at $@.part)
	mv "$@.part" "$@"
	case "$@" in *.ape) chmod +x "$@" ;; esac

verify:
	@# Check every download against its pinned digest.
	$(call log, verify, checking $(words $(deps.files)) download(s) against their pinned digests)
	cd $(HERE) && printf '%s  %s\n' \
	  $(fossil.sha256) $(fossil.tarball) \
	  $(ctags.sha256) $(ctags.tarball) \
	  $(jansson.sha256) $(jansson.tarball) \
	  $(if $(filter $(HERE)cosmocc,$(cosmocc.dir)),$(cosmocc.sha256) $(cosmocc.zip)) \
	  $(microdot.sha256) $(microdot.wheel) \
	| $(sha256) --strict -c ->/dev/null \
	  || $(call die, verify, a download does not match its pin -- remove it and rerun make deps)

amk: $(if $(filter $(amk.dir)/amk,$(amk)),amk.pinned)
	@# The amk the artifact is made from, alone: the pinned one landed first when it is the one named, then found, new enough, and named with its version.
	command -v $(amk) >/dev/null || $(call die, amk, no '$(amk)' on PATH -- install amk or pass amk=FILE or run make amk.pinned and put $(amk.dir) on PATH)
	$(amk) --help 2>&1 | grep -q -- --bundle-main || $(call die, amk, the amk at $$(command -v $(amk)) has no --bundle-main -- it is too old)
	$(call log, amk, using $$(command -v $(amk)) -- $$($(amk) --help 2>&1 | sed -n 's/^This program is \(amk [^ ]*\).*/\1/p'))
	$(amk) --help 2>&1 | grep -q -- --cpython || $(call log, amk, this amk carries no python -- plugins written in python will not run from the binary it makes)

amk.pinned: $(HERE)$(amk.file)
	@# The pinned release for a host with no amk: fetched, checked against its digest, and landed as $(amk.dir)/amk.
	cd $(HERE) && printf '%s  %s\n' $(amk.sha256) $(amk.file) | $(sha256) --strict -c ->/dev/null \
	  || $(call die, amk.pinned, $(amk.file) does not match its pin -- remove it and rerun make amk.pinned)
	mkdir -p $(amk.dir) && install -m 0755 $(HERE)$(amk.file) $(amk.dir)/amk
	$(call log, amk.pinned, amk $(amk.version) is at $(amk.dir)/amk)

toolchain: $(cosmocc.dir)/bin/cosmocc
	@# Unpack cosmocc beside the downloads unless cosmocc.dir names an installed copy.
$(HERE)cosmocc/bin/cosmocc: $(HERE)$(cosmocc.zip)
	$(call log, toolchain, unpacking $(cosmocc.zip) into $(HERE)cosmocc)
	mkdir -p $(HERE)cosmocc
	unzip -q -o $< -d $(HERE)cosmocc
	chmod +x $(HERE)cosmocc/bin/*
	touch $@

#░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░

unpack: $(fossil.src)/.unpacked
	@# Unpack fossil as released into a fresh tree.
$(fossil.src)/.unpacked: $(HERE)$(fossil.tarball)
	$(call log, unpack, unpacking $(fossil.tarball) into $(fossil.src))
	rm -rf $(fossil.src) && mkdir -p $(fossil.src)
	tar xzf $< -C $(fossil.src) --strip-components=1
	touch $@

# Fossil is compiled in its tree as a fat ape, with zlib archived for both arches.
$(fossil.src)/compat/zlib/libz.a: $(fossil.src)/.unpacked $(cosmocc.dir)/bin/cosmocc
	$(call log, build, zlib from fossil's compat tree for both arches)
	cd $(@D) && env $(cosmocc.env) bash -c 'for o in $(zlib.objs); do cosmocc -O2 -c $$o.c -o $$o.o; done' \
	  && rm -f libz.a .aarch64/libz.a \
	  && env $(cosmocc.env) cosmoar rcs libz.a $(addsuffix .o,$(zlib.objs))
$(fossil.ape): $(fossil.src)/compat/zlib/libz.a $(fossil.include)
	$(call log, build, fossil $(fossil.version) for cosmocc -- log at $(fossil.src)/build.log)
	cd $(fossil.src) && env $(cosmocc.env) ./configure $(fossil.configure) >build.log 2>&1 \
	  || $(call die, build, configure -- see the tail of $(fossil.src)/build.log)
	cd $(fossil.src) && env $(cosmocc.env) make -j$(jobs) >>build.log 2>&1 \
	  || $(call die, build, compile -- see the tail of $(fossil.src)/build.log)
	mkdir -p $(@D) && install -m 0755 $(fossil.src)/fossil $@

# jansson is installed into a prefix of its own; its install skips the aarch64 archive beside the fat one, so that is copied by hand.
$(jansson.prefix)/lib/libjansson.a: $(HERE)$(jansson.tarball) $(cosmocc.dir)/bin/cosmocc
	$(call log, build, jansson $(jansson.version) for cosmocc -- log at $(jansson.src)/build.log)
	rm -rf $(jansson.src) $(jansson.prefix) && mkdir -p $(jansson.src)
	tar xzf $< -C $(jansson.src) --strip-components=1
	cd $(jansson.src) && env $(cosmocc.env) ./configure $(cosmo.autoconf) --prefix=$(jansson.prefix) --disable-shared --enable-static >build.log 2>&1 \
	  && env $(cosmocc.env) make -j$(jobs) install >>build.log 2>&1 \
	  || $(call die, build, jansson -- see the tail of $(jansson.src)/build.log)
	mkdir -p $(jansson.prefix)/lib/.aarch64 && cp $(jansson.src)/src/.libs/.aarch64/libjansson.a $(jansson.prefix)/lib/.aarch64/

$(ctags.ape): $(HERE)$(ctags.tarball) $(jansson.prefix)/lib/libjansson.a
	$(call log, build, ctags $(ctags.version) for cosmocc -- log at $(ctags.src)/build.log)
	rm -rf $(ctags.src) && mkdir -p $(ctags.src)
	tar xzf $< -C $(ctags.src) --strip-components=1
	cd $(ctags.src) && env $(cosmocc.env) ./configure $(ctags.configure) >build.log 2>&1 \
	  || $(call die, build, ctags configure -- see the tail of $(ctags.src)/build.log)
	cd $(ctags.src) && env $(cosmocc.env) make -j$(jobs) ctags >>build.log 2>&1 \
	  || $(call die, build, ctags compile -- see the tail of $(ctags.src)/build.log)
	mkdir -p $(@D) && install -m 0755 $(ctags.src)/ctags $@

repack:
	@# The artifact from the fossil already compiled: the payload staged and copied into amk, seconds; a change to the payload needs no compile.
	[ -x $(fossil.ape) ] && [ -x $(ctags.ape) ] || $(call die, repack, no compiled $(fossil.ape) or $(ctags.ape) -- run make build first)
	$(MAKE) $(artifact)

# The payload's file list, rewritten only when it changes, so a plugin or file removed restages the payload too.
payload.list := build/payload.list
$(payload.list): FORCE
	@mkdir -p $(@D) && printf '%s\n' $(sort $(payload.files)) >$@.new \
	  && { cmp -s $@.new $@ && rm -f $@.new || mv -f $@.new $@; }

.PHONY: FORCE
FORCE:

$(artifact): $(fossil.ape) $(ctags.ape) $(payload.files) $(payload.list) $(HERE)Makefile $(wildcard $(amk)) | amk
	[ -n '$(payload.plugins)' ] || $(call die, build, no plugin under $(payload.dir) to bundle)
	[ -n '$(PYTHON)' ] || $(call die, build, no python3 on PATH can run pip -- pass PYTHON=FILE)
	@# Plugins' vendored web assets are fetched, not tracked; the top-level deps puts them in place before they are copied.
	$(MAKE) -C $(HERE).. deps
	$(call log, build, staging tkt and fossil with plugin(s) $(payload.plugins) for the payload)
	rm -rf build/payload && mkdir -p build/payload/libexec build/payload/bin build/payload/share/tkt/plugins build/payload/$(python.site)
	install -m 0644 $(launcher.src) build/payload/libexec/
	install -m 0644 $(payload.config) build/payload/
	install -m 0755 $(fossil.ape) build/payload/bin/fossil
	install -m 0755 $(ctags.ape) build/payload/bin/ctags
	tar -C $(payload.dir) $(addprefix --exclude ,$(payload.skip)) -cf - $(payload.plugins) | tar -C build/payload/share/tkt/plugins -xf -
	@# Microdot is unpacked from its wheel, checked against its pin here too, since a repack skips deps.
	cd $(HERE) && printf '%s  %s\n' $(microdot.sha256) $(microdot.wheel) | $(sha256) --strict -c ->/dev/null \
	  || $(call die, build, $(microdot.wheel) does not match its pin -- remove it and rerun make deps)
	unzip -q -o $(HERE)$(microdot.wheel) 'microdot/*' -x '*.pyi' -d build/payload/$(python.site)
	$(python.pip) --target build/payload/$(python.site) $(HERE).. || $(call die, build, pip could not install libtkt)
	rm -rf build/payload/$(python.site)/bin
	install -m 0644 $(payload.site) build/payload/$(python.site)/
	$(python.pip) --target build/payload/$(python.site) $(addprefix -r ,$(python.reqs)) \
	  || $(call die, build, pip could not install $(notdir $(python.reqs)))
	! find build/payload/$(python.site) -name '*.so' -o -name '*.dylib' | grep -q . \
	  || $(call die, build, a native extension landed in the payload -- amk's python cannot load it)
	@# Two copies of amk: the first gains the entry, the second the rest of the payload.
	mkdir -p $(@D) && rm -f $@ build/tkt.entry
	$(amk) --bundle-main $(entry.src) --out build/tkt.entry >/dev/null
	cd build/payload && sh ../tkt.entry --bundle-cp tkt.json libexec bin share lib /zip/ --out $(abspath $@) >/dev/null
	$(call log, build, artifact $@ is ready)

#░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░

# the banner's own version line, the one part both builds print alike
tkt.version = grep -m1 '"version"'

# A host with no ape loader registered cannot exec the file directly; sh runs the bootstrap.
# PATH holds only the system dirs, so a pass proves the payload's fossil, bash and jq, never the host's; the home and the cache start empty.
omni.run = env PATH=/usr/bin:/bin HOME="$$t/home" USER="$${USER:-tkt}" XDG_CACHE_HOME="$$t/cache" sh $(abspath $(artifact))
smoke: $(artifact)
	@# The ape header, the payload, then tkt from a cold cache: the version banner, a scratch tracker with one ticket, and each shipped plugin found inside the binary with nothing copied out.
	$(call log, smoke, $(artifact) against a scratch tracker)
	head -c 6 $(artifact) | grep -qx 'MZqFpD' || $(call die, smoke, $(artifact) has no ape header)
	members=$$(sh $(artifact) --bundle-ls); \
	  for m in $(payload.members); do \
	    grep -qx "$$m" <<<"$$members" || $(call die, smoke, no $$m in the payload); done; \
	  for p in $(payload.plugins); do \
	    grep -qE "^/zip/share/tkt/plugins/$$p/((main|web)\.[a-z]+|web/.+|tkt\.json)$$" <<<"$$members" || $(call die, smoke, no entry of the plugin $$p in the payload); done; \
	  ! grep -qE '/(node_modules|__pycache__)/' <<<"$$members" || $(call die, smoke, build leftovers in the payload); \
	  ! grep -qE '^/zip/share/tkt/(jobs/|tkt\.pid$$|tkt\.json$$)' <<<"$$members" || $(call die, smoke, a project's own state in the payload)
	t=$$(mktemp -d) && trap 'rm -rf "$$t"' EXIT; mkdir "$$t/home" "$$t/w"; \
	  [ "$$(cd "$$t/w" && $(omni.run) version | $(tkt.version))" = "$$(cd "$$t/w" && bash $(payload.script) version | $(tkt.version))" ] || $(call die, smoke, version banner); \
	  [ -x "$$(echo $$t/cache/amk/*/bin/fossil)" ] || $(call die, smoke, the payload's tools did not unpack into the cache); \
	  cd "$$t/w" \
	  && $(omni.run) init >/dev/null 2>&1 \
	  && echo body | $(omni.run) new title=smoke >/dev/null \
	  && $(omni.run) list | grep -q smoke \
	  || $(call die, smoke, scratch tracker round trip); \
	  $(omni.run) skill | grep -qx '## Plugins' || $(call die, smoke, tkt did not find the plugins the binary carries); \
	  [ ! -e .tkt/plugins ] || $(call die, smoke, plugins were copied into the project); \
	  py=$$(echo "$$t"/cache/amk/*/bin/python3); \
	  [ ! -e "$$py" ] || env PATH=/usr/bin:/bin HOME="$$t/home" XDG_CACHE_HOME="$$t/cache" sh "$$py" -c 'import microdot.wsgi, sopel.bot, sqlalchemy' \
	    || $(call die, smoke, the python the binary carries cannot import microdot or sopel)
	$(call log, smoke, passed)

# The image: docker execs an entrypoint without the shell an ape needs, so the context holds an assimilated executable per arch; BuildKit is required, since the legacy builder leaves the target arch empty.
docker.dir    := build/docker
docker.arches := amd64 arm64
docker.image  ?= tkt
docker.tag    ?= $(lastword $(shell bash $(payload.script) --version))
assimilate.amd64 := -x
assimilate.arm64 := -a
# A scratch project mounted as the work tree and run as the caller, so what a run leaves is the caller's; each run starts a fresh home, so the payload's tools unpack from cold.
docker.run = docker run --rm -i --user "$$(id -u):$$(id -g)" -e HOME=/tmp -e USER=tkt -v "$$t:/work" $(docker.image):$(docker.tag)

build.docker: $(docker.dir)/.context
	@# The image from the artifact make build lands, for this platform, tagged $(docker.image):$(docker.tag).
	$(call log, build.docker, building $(docker.image):$(docker.tag) from $(docker.dir))
	DOCKER_BUILDKIT=1 docker build -q -f $(HERE)Dockerfile --target tkt -t $(docker.image):$(docker.tag) $(docker.dir) >/dev/null
	$(call log, build.docker, image $(docker.image):$(docker.tag) is ready -- $(docker.dir) is its context for every arch)
$(docker.dir)/.context: $(artifact) $(cosmocc.dir)/bin/cosmocc
	$(call log, build.docker, assimilating $(artifact) to an ELF for each of $(docker.arches))
	rm -rf $(docker.dir) && mkdir -p $(addprefix $(docker.dir)/,$(docker.arches))
	$(foreach a,$(docker.arches), \
	  sh $(cosmocc.dir)/bin/assimilate -e $(assimilate.$(a)) -o $(docker.dir)/$(a)/tkt $(artifact) >/dev/null \
	  && chmod 0755 $(docker.dir)/$(a)/tkt;)
	touch $@

smoke.docker: build.docker
	@# The image against a scratch tracker mounted as its work tree: the version banner, then one ticket made and listed with the image's own fossil, bash and jq.
	$(call log, smoke.docker, $(docker.image):$(docker.tag) against a scratch tracker)
	t=$$(mktemp -d) && trap 'rm -rf "$$t"' EXIT; \
	  [ "$$($(docker.run) version </dev/null | $(tkt.version))" = "$$(cd "$$t" && bash $(payload.script) version | $(tkt.version))" ] || $(call die, smoke.docker, version banner); \
	  $(docker.run) init </dev/null >/dev/null 2>&1 \
	  && echo body | $(docker.run) new title=smoke >/dev/null \
	  && $(docker.run) list </dev/null | grep -q smoke \
	  || $(call die, smoke.docker, scratch tracker round trip)
	$(call log, smoke.docker, the image passes smoke)

stat:
	@# What is built here: the artifact and the inputs kept to stay incremental.
	printf '%-8s %-28s %-6s %s\n' kind path size what
	$(call show, deliver, $(deliverable), the copy make build lands for a caller)
	$(call show, artifact, $(artifact), amk with the tkt payload -- for smoke and release)
	$(call show, input, $(fossil.ape), fossil as compiled -- a payload member)
	$(call show, input, $(fossil.src), the fossil tree as released)
	$(call show, input, $(ctags.ape), ctags as compiled -- a payload member)
	$(call show, input, $(cosmocc.dir), the toolchain)
	printf '%-8s %-28s %-6s %s\n' tool "$$(command -v $(amk) || echo -)" - "$$($(amk) --help 2>&1 | sed -n 's/^This program is \(amk [^ ]*\).*/\1/p') -- what the next build is made from"

clean:
	@# Drop the deliverable, build trees and outputs; the downloads and cosmocc stay.
	$(call log, clean, dropping $(deliverable) build out -- the downloads and cosmocc stay)
	rm -rf $(deliverable) build out
