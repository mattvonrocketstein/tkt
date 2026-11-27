<!-- generated from docs/plugins/wiki.md.j2 by make docs; edit that file instead -->
# wiki


`tkt wiki` for reading and writing the project pages agents keep current.


## CLI

| Command | Effect |
| --- | --- |
| `tkt wiki list [-f default\|json \| --json] [prefix]` | The pages, or those under a prefix: name, size and last update. |
| `tkt wiki show <page> [--version <version>]` | A page's text, or an earlier version's; the current version, which put --base wants, goes to stderr. |
| `tkt wiki history [-f default\|json \| --json] <page>` | Every version of a page, newest first: version, time, user, and whether it was a removal. |
| `tkt wiki put <page> [--base <base>] [--force] [--file <file>]` | Create or replace a page from a file, else stdin, else the user's editor. |
| `tkt wiki undo <page> [--base <base>] [--force]` | Write the version before the latest back as a new version; nothing is lost, and a second undo redoes. |
| `tkt wiki rm <page> [--base <base>] [--force]` | Retire a page; its history stays in fossil. |
| `tkt wiki copy <page> <new-page> [--force]` | Start a page from a templates/ page. |

--base refuses the write when the page changed since that version. agents/ pages steer agents and need --force, as does copying a page that is not a template.

## Web UI

Two menu entries over fossil's own wiki: **Project Wiki** lists the wiki pages, and **New Wiki Page** opens fossil's `/wikinew`.

<a id="roles"></a>
## Roles

| Role | File |
| --- | --- |
| BCP 14 Spec Writer | [roles/bcp-14.md](roles/bcp-14.md) |
| Technical Writer | [roles/technical-writer.md](roles/technical-writer.md) |

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "core": true,
  "main": "/rptview?title=Wiki+Pages",
  "shortcut": [
    {
      "key": "w",
      "url": "/rptview?title=Wiki+Pages",
      "label": "wiki"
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
      "url": "/rptview?title=Wiki+Pages",
      "cap": "j"
    }
  ],
  "actions": [
    {
      "name": "template-echo",
      "label": "Echo Template Name",
      "icon": "template",
      "scope": "template",
      "command": "echo template: {wiki_page}"
    },
    {
      "name": "wiki-elaborate",
      "label": "Elaborate",
      "icon": "sparkles",
      "scope": "instance",
      "prompt": "@{plugin_dir}/prompts/wiki-elaborate.prompt"
    }
  ]
}
```

<a id="schema"></a>
## Schema

This plugin does not have a config schema.




