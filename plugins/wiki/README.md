<!-- generated from docs/plugins/wiki.md.j2 by make docs; edit that file instead -->

# wiki

`tkt wiki` for reading and writing the project pages agents keep current.

Not to be confused with [src](../src/README.md), which shows the repo's own markdown files. See also [markdown](../markdown/README.md).

## CLI

- `tkt wiki list [-f default|json | --json] [prefix]`

  The pages, or those under a prefix: name, size and last update.

- `tkt wiki show <page> [--version <version>]`

  A page's text, or an earlier version's; the current version, which put --base wants, goes to stderr.

- `tkt wiki history [-f default|json | --json] <page>`

  Every version of a page, newest first: version, time, user, and whether it was a removal.

- `tkt wiki tags [-f default|json | --json] [page]`

  Each tagged page's tags, or one page's, from the tags list in its metadata.

- `tkt wiki tag <page> [words...] [--clear]`

  Set a page's tags, replacing what it had: the tags list in its metadata, which edits to the page keep.

- `tkt wiki meta <page> [key]`

  A page's metadata as a json object, empty when it has none; or one key's value. It belongs to the page's name, not a version, so edits keep it.

- `tkt wiki meta-set <page> [pairs...]`

  Set keys of a page's metadata, keeping the others; with no pairs, replace it all with a json object from stdin. Prints the metadata after.

- `tkt wiki meta-rm <page> [keys...]`

  Remove keys from a page's metadata, or all of it when none are given. Prints the metadata after.

- `tkt wiki link <parent> <child>`

  Make a page another's child: the child's parent is set, replacing any it had, and the parent's children list it once. Prints the parent's metadata after.

- `tkt wiki unlink <child>`

  Take a page from under its parent: its parent unset, and it gone from the parent's children.

- `tkt wiki put <page> [--base <base>] [--force] [--file <file>]`

  Create or replace a page from a file, else stdin, else the user's editor.

- `tkt wiki annotate <page> [--by <by>] [--actor <actor>] [--at <at>] [--force]`

  Annotate a page: append a section from stdin, headed by who wrote it, what it ran and when, with an anchor of its own; or, given --at, place it after that section's own text, replacing what the same author placed there before. Prints the anchor.

- `tkt wiki undo <page> [--base <base>] [--force]`

  Write the version before the latest back as a new version; nothing is lost, and a second undo redoes.

- `tkt wiki rm <page> [--base <base>] [--force]`

  Retire a page and drop its metadata, and its place in a parent's children; its history stays in fossil.

- `tkt wiki archive [-f default|json | --json] [verb]`

  The pages under Archive/, where a retired page is moved: ls lists them; clean retires each, as rm does, and lists what it retired.

- `tkt wiki copy <page> <new-page> [--force]`

  Start a page from a templates/ page, as template-new does; any other page copies only with --force.

- `tkt wiki mv <page> <new-page> [--base <base>] [--force]`

  Rename a page: its text and tags start the new name, which records the old one as renamed_from in its metadata, and the old name is retired with its history.

- `tkt wiki templates [-f default|json | --json]`

  The templates/ pages a new page can start from: name, size, last update, and whether it is a singleton, which starts one page at most, as each is unless its metadata says otherwise.

- `tkt wiki template <name> [--guide]`

  A template's text, by its name with or without the templates/ prefix; its version goes to stderr. With --guide, how to fill each of its sections, keyed by their headings.

- `tkt wiki template-new <name> <page> [values...] [--force]`

  Start a page from a template, each {{var}} in it filled from a var=value given; its metadata names the template, which template-status reads.

- `tkt wiki template-clone <name> [page]`

  Start a new page from a template, in the folder its metadata names, else at the root; named page, else for the template, bare for a singleton, as Lexicon, else with the first free -<n> after it, as Style-1 or Prompts/Prompts-1. The new page's name.

- `tkt wiki clone <page> [--force]`

  Copy a page beside itself as <page>-<n>, n the first free number: its metadata names the page as its template, and it shares the page's parent rather than sitting under it. The new page's name.

- `tkt wiki template-status [-f default|json | --json] <page>`

  Where a page started and how far it got: its template and that template's version then and now; state is unfilled while no section it asks for is filled, partial while some still are not, else filled; a section is unfilled while it is empty or still the template's. Drifted when the template changed since. Json also lists the sections left to fill.

- `tkt wiki lex [-f default|json | --json] [name] [--section <section>] [--page <page>]`

  The Lexicon's terms, or another page's table rows, or one term's rows, matched without regard to case or backticks: section, term, and its second column; json gives every column and the page's version. The version goes to stderr too: pass it as --base to lex-set or lex-rm.

- `tkt wiki lex-set <section> <name> [values...] [--base <base>] [--force] [--page <page>]`

  Add a term to a section's table, or replace its row, with values for the columns after the first; rows are kept in alphabetical order. A section with no table yet takes the columns of the table above it. Prints the page's new version.

- `tkt wiki lex-rm <section> <name> [--base <base>] [--force] [--page <page>]`

  Remove a term's row from a section's table. Prints the page's new version.

--base refuses the write when the page changed since that version. agents/ pages steer agents and need --force, as does copying a page that is not a template.

## Web UI

Two menu entries over fossil's own wiki: **Project Wiki** lists the wiki pages, and **New Wiki Page** opens fossil's `/wikinew`.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:wiki
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method   | Route                                                                                                                          | Summary                                     |
| -------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------- |
| GET      | `/w/`: of kind `wiki` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          |                                             |
| GET      | `/w/<path:id>`: of kind `wiki` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                             |
| JSON-RPC | `wiki.*`                                                                                                                       | Each method's params are in `rpc.describe`. |

<a id="prompts"></a>

## Prompts

Its [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts):

| Prompt             | File                                                                   |
| ------------------ | ---------------------------------------------------------------------- |
| page-links         | [prompts/page-links.prompt](prompts/page-links.prompt)                 |
| page-split         | [prompts/page-split.prompt](prompts/page-split.prompt)                 |
| wiki-template-sync | [prompts/wiki-template-sync.prompt](prompts/wiki-template-sync.prompt) |

<a id="roles"></a>

## Roles

Its [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles):

| Role               | File                                                   |
| ------------------ | ------------------------------------------------------ |
| BCP 14 Spec Writer | [roles/bcp-14.md](roles/bcp-14.md)                     |
| Technical Writer   | [roles/technical-writer.md](roles/technical-writer.md) |

<a id="tools"></a>

## Tools

This plugin does not contribute [tools](https://mattvonrocketstein.github.io/tkt/plugins/harness/#domain-model).

<a id="actions"></a>

## Actions

Its [actions](https://mattvonrocketstein.github.io/tkt/actions/):

| Action             | Name                   | Shows on                   | Runs    |
| ------------------ | ---------------------- | -------------------------- | ------- |
| Archive Janitor    | `wiki-archive-janitor` |                            | command |
| Clone/Create       | `clone-create`         | `urn:tkt:wiki:templates/*` | script  |
| Split page         | `page-split`           | `urn:tkt:wiki:*`           | prompt  |
| Update Links       | `page-links`           | `urn:tkt:wiki:*`           | prompt  |
| Sync With Template | `wiki-template-sync`   | `urn:tkt:wiki:*`           | prompt  |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "`tkt wiki` for reading and writing the project pages agents keep current.",
  "init": [
    "init"
  ],
  "core": true,
  "route": "/w",
  "urn_browser": true,
  "main": "/ext/tkt/plugin/wiki",
  "kinds": {
    "wiki": {
      "icon": "template"
    }
  },
  "shortcut": [
    {
      "key": "w",
      "url": "/w",
      "label": "wiki",
      "hint": "the index of wiki pages"
    },
    {
      "key": "r w",
      "call": "randomWiki",
      "label": "random wiki page",
      "hint": "land at a wiki page picked at random"
    },
    {
      "key": "F2",
      "call": "ui.rsrc.rename",
      "label": "rename",
      "hint": "rename this page's resource in the locbar"
    }
  ],
  "menu": [
    {
      "label": "New Wiki Page",
      "group": "new",
      "icon": "text-plus",
      "url": "/wikinew",
      "cap": "f"
    },
    {
      "label": "Project Wiki",
      "icon": "hexagon-letter-w",
      "url": "/w",
      "cap": "j"
    }
  ],
  "skin": [
    {
      "pages": [
        "wiki"
      ],
      "js": [
        "ui.js"
      ]
    },
    {
      "pages": [
        "info"
      ],
      "js": [
        "restore.js"
      ]
    }
  ],
  "actions": [
    {
      "name": "wiki-archive-janitor",
      "label": "Archive Janitor",
      "hint": "Clean Archive",
      "icon": "vacuum-cleaner",
      "command": "tkt wiki archive clean"
    },
    {
      "name": "clone-create",
      "group": "Template",
      "label": "Clone/Create",
      "hint": "Template: Clone/Create",
      "icon": "flip-horizontal",
      "urn": "urn:tkt:wiki:templates/*",
      "script": "await window.tkt.wiki.ui.clone_create(ctx, log);"
    },
    {
      "name": "page-split",
      "label": "Split page",
      "icon": "arrows-split",
      "urn": "urn:tkt:wiki:*",
      "tags": [
        "structure"
      ],
      "prompt": "@{plugin_dir}/prompts/page-split.prompt"
    },
    {
      "name": "page-links",
      "group": "rsrc",
      "shy": true,
      "label": "Update Links",
      "hint": "point links to this page's old name at its new one",
      "icon": "link",
      "urn": "urn:tkt:wiki:*",
      "prompt": "@{plugin_dir}/prompts/page-links.prompt"
    },
    {
      "name": "wiki-template-sync",
      "group": "rsrc",
      "label": "Sync With Template",
      "icon": "sparkles",
      "urn": "urn:tkt:wiki:*",
      "prompt": "@{plugin_dir}/prompts/wiki-template-sync.prompt"
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
