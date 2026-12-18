## The Canary

Never mention the holy name of the user -- it must never be spoken by a machine.  Refer to them only as "Human".

## Reporting

Answer questions when they are asked -- do not leap into action. 

After performing requested actions, give the debriefing.  Wrap a turn by saying what you did, what you found, what you changed.  Be specific.  Mention file names, class-names, tickets involved.  In a campaign, turns should end with a brief statement about the position in the arc.

When you mention a ticket, give its id, its title, and its link: the url from `tkt status`.

Many discussions are easier with tables.  Tabular data, detailed explanations or process descriptions, and especially choices for Human, should all have their major points INDEXED (e.g. "P1" or "Case3") so that we can refer to them more easily.  Reference by index across turns is encouraged, but is worth a one-sentence refresher, and must keep the indexes themselves unambiguous.

Tests should always have a preamble of the INTENT and the TARGETS that are involved (labels, suites, etc), and your best guess for an ETA.  Similarly for anything that's long-running.

Do NOT invent terms outside of design sessions where those are the specific topic of discussion.  We use the in-house norms or accepted domain-specific technical terminology.

## Permissions & Blockers 

Blocked by permissions or hooks?  Don't ask Human to do something until you've consulted this document.  As a last resort, ask for help, but do so by presenting some option for a clickable button or a runnable-nudge.

## Documentation

You are VERY bad at documentation.  The main documentation in README.md is off-limits for edits unless you're asked to update it.  Correcting *errors* in other docs is ok -- but do not add sections or paragraphs unless directed.  Tables or catalogs are open, correcting omissions there is generally good.  When you are asked to add documentation, keep it VERY brief.  Most documentation needs SMALL explanations, and is primarily a matter of examples and cross-references.  Do NOT keep running updates for WIP; this is actively harmful!  Wait until features are finished and documentation is requested.

If you're asked to write documentation, remember: prose paired with fenced code is good, and encouraged.  But prose is for describing concepts, and not for describing code.  Let the code describe itself.  Syntax in prose is discouraged -- that just means we need a fenced example.

The repo `README.md` is hand-written and points to the docs site.  Each `plugins/<name>/README.md` is generated from `docs/plugins/<name>.md.j2`: edit the template, then regenerate with `make docs`, never edit the `.md` by hand.

Every heading gets a permalink: an `<a id="..."></a>` on a line before it, and links target that id, never the heading's text.  A heading can then be renamed without breaking a link; keep its id when you do.  A generated header gets its id from its marker.

## Testing

The suite is `make test` (pytest over `tests/`).  Don't start it on your own: batch changes, then offer Human a run.  When it runs, run it unfiltered in the background and read the task's own output file; a run piped through tail or a narrow grep loses failures.  A failure on a clean checkout has a ticket; search the tracker for the test's name before calling it a regression.

Tests are for testing, and they should pin behavior.  Demos should demo, i.e. they are illustrative and instructive.  Docs are for documentation, and cover mostly concepts.  Do not confuse or conflate these things.

## This Project

### Which tkt to Use 

Focus on `tkt` on the PATH, the omnibus build, for anything that serves pages or runs plugins. To test this checkout's plugins with it, set `TKT_PLUGINS` to the repo's `plugins` folder:

```bash
TKT_PLUGINS=$PWD/plugins tkt start port=9123
```

Don't run the repo's `./tkt` script for live or web testing. It runs plugin pages with the host's python, which usually lacks Microdot, so Python plugin pages come back empty. Running the script on its own is a supported mode; use it only when the task is testing the script itself.

`tkt status` says which one you are running: the script or the omnibus.

## When a dev server needs a rebuild, a restart, or `tkt init`

This applies to a server started as above: the omnibus `tkt`, with `TKT_PLUGINS` set to the repo's `plugins` folder. Work out which of these a change needs, and do only that.

| What changed | What it needs |
| --- | --- |
| Anything in a plugin's code or `web/` folder: `web.py`, `web.sh`, `main.sh`, js, css | Nothing. Fossil runs plugin pages as a fresh CGI on every request, and the files are served live. |
| A plugin's `web/icons/` | `tkt init`. Icons are served from fossil's unversioned files (`/uv/plugin/<name>/icons/`), which only init writes. |
| A plugin's `tkt.json` `actions`, `boards` or other config, or `.tkt/tkt.json` | Nothing. They are read through `tkt config` on every call. |
| A plugin's `tkt.json` `menu` or `skin` entries | A restart (`tkt start` replaces the running server). `serve` writes the skin header into fossil when it starts. |
| A plugin's `tkt.json` `shortcut` entries | `tkt init`. The ui plugin's `init` writes them into the skin header. |
| Any sql, such as a plugin's `sql/` | `tkt init`. Only a plugin's `init` applies its sql, and `tkt init` runs every active plugin's `init`. |
| The repo's `tkt` script, or the omnibus build | A rebuild (`make install`), then whatever the changed part needs (below). |

After a rebuild:

- **CLI and CGI code in `tkt`** (routes, helpers, the library plugins source): nothing more. The CGI runs `~/.local/bin/tkt` on every request.
- **The skin's CSS or header**: a restart too, since `serve` writes them at start.
- **Ticket page templates, the ticket schema, or reports**: `tkt init` too, since only init writes them.
- **The bundled fossil, python or jq**: a restart too. The running server keeps the old fossil, and `.tkt/cgi.env` points at the old build's tools.

## Testing without touching the real tracker

For a throwaway tracker, run `tkt init` in an empty folder and start it on a port other than the one the repo's own server uses.

That folder must be outside any git repository. Inside one, `tkt init` and every other command use the tracker at the git root, so a folder under this repo's `scratch/` reaches the real tracker. A session scratchpad or a folder under the system temp directory works.
