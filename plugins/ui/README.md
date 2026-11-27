<!-- generated from docs/plugins/ui.md.j2 by make docs; edit that file instead -->
# ui


Reusable page pieces for every tkt page: fossil's own pages and the pages plugins serve. There's no command. It has a `web/` folder that the skin loads everywhere, a page that shows its components, and an `init` that adds demo tickets on `tkt init --demo`.


## CLI

This plugin does not contribute a CLI.

## Web UI

**UI Components**, a shy entry in the menu's lab group, opens `/ext/tkt/plugin/ui`. It shows the [API](#api) live: toasts, progress, a modal, the thinking logo and pulse, icons and copy buttons, and a tabbed card. It also has a [gamja](#gamja) console and notebook.

Beyond that page, its CSS and scripts style and drive every other page; see [How it loads](#how-it-loads) and [Look and feel](#look-and-feel).

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "core": true,
  "docs": {
    "base_url": "/ext/tkt/plugin/static/docs"
  },
  "site": {
    "logo": {
      "icon": "cube-grid",
      "thinking": "cube-grid-spread",
      "group": [
        "Kanban",
        "IRC",
        "Services",
        "Plugins",
        "------",
        "project",
        "admin",
        "agents",
        "------",
        "coordination",
        "MCP",
        "JSON-RPC",
        "------",
        "core",
        "display"
      ]
    },
    "home": {
      "label": "{project_name}"
    }
  },
  "shortcut": [
    {
      "key": "?",
      "call": "keysHelp",
      "label": "help",
      "hint": "this list of keys"
    },
    {
      "key": "d",
      "group": "display",
      "label": "display menu"
    },
    {
      "key": "/",
      "url": "/search",
      "label": "search",
      "hint": "search tickets, wiki and forum"
    },
    {
      "key": ".",
      "call": "toggleShy",
      "label": "more menu",
      "hint": "show or hide the menu entries and footer details kept out of the way"
    },
    {
      "key": "\\",
      "call": "ui.console.quake.toggle",
      "label": "quake console",
      "hint": "drop a console from the header's page subtitle, or put it away"
    },
    {
      "key": ",",
      "call": "siteMenu",
      "label": "site menu",
      "hint": "open the logo's menu, from anywhere on the page"
    },
    {
      "key": "h",
      "url": "/rptview?title=Recent+Activity",
      "label": "home",
      "hint": "the project's home, its recent activity"
    },
    {
      "key": "n",
      "url": "/tktnew",
      "label": "new ticket"
    }
  ],
  "menu_groups": {
    "new": {
      "label": "New",
      "icon": "square-dashed-plus"
    },
    "core": {
      "label": "Core",
      "icon": "stack",
      "members": [
        "All Reports"
      ]
    },
    "admin": {
      "label": "Admin",
      "icon": "crown"
    },
    "agents": {
      "label": "Agents",
      "icon": "robot"
    },
    "coordination": {
      "label": "Coordination",
      "icon": "messages",
      "members": [
        "Project Wiki"
      ]
    },
    "lab": {
      "label": "Lab",
      "icon": "flask"
    }
  },
  "websocket": {
    "description": "Follows a job log or a service log under .tkt, its path there the arg, from its last 200 lines.",
    "args": [
      "irc.log",
      "hub.log"
    ]
  },
  "menu": [
    {
      "label": "Search",
      "icon": "search",
      "tooltip": "Search (/)",
      "url": "/search"
    },
    {
      "label": "Docs",
      "icon": "info-circle",
      "url": "/ext/tkt/plugin/static/docs",
      "section": "site"
    },
    {
      "label": "UI Components",
      "icon": "components",
      "group": "lab",
      "shy": true
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "css": [
        "ui.css",
        "ref.css"
      ],
      "js": [
        "ui.js",
        "ui-shortcuts.js",
        "urn.js",
        "ref.js"
      ]
    },
    {
      "pages": [
        "rptview"
      ],
      "js": [
        "report.js"
      ]
    },
    {
      "pages": [
        "tktview"
      ],
      "js": [
        "ticket.js"
      ]
    },
    {
      "pages": [
        "tktnew"
      ],
      "js": [
        "tktnew.js"
      ]
    }
  ]
}
```

<a id="schema"></a>
## Schema

The plugin's config schema[^schema]:


<details><summary>Schema reference</summary>

<div class="schema-ref" markdown="1">

<p class="schema-def"><a id="schema-ui"></a>UI plugin</p>

The ui plugin's part of tkt config: plugins.ui, over the plugin schema all plugins share.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `description` | `string` |  | What the plugin is for, in markdown; its page in plugman shows it. |
| `main` | `string` |  | The url of the plugin's main view, which its docs link to; defaults to its own page when a menu entry has no url, else its first menu url. |
| `enabled` | `boolean` | `true` | Whether the plugin is in use on this tracker. |
| `core` | `boolean` | `false` | A core plugin cannot be disabled; enabled false is ignored. |
| `requires` | [Requires](#schema-requires) |  | What an enabled plugin needs from the host, checked by its command, tkt init and tkt start. |
| `cli_name` | `string` |  | The word after tkt that runs this plugin's command; defaults to the plugin's folder name. |
| `kind` | `string` |  | The kind its urns name, as in urn:tkt:<kind>:<id>; defaults to the plugin's folder name. |
| `menu` | array of [Menu entry](#schema-menu-entry) |  | Menu |
| `shortcut` | array of [Shortcut](#schema-shortcut) |  | Keys this plugin owns on every page; tkt init gathers them from all plugins, the first to claim a key winning. |
| `menu_groups` | [Menu groups](#schema-menu-groups) |  | Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins. |
| `actions` | array of [Action](#schema-action) |  | Buttons in the web ui that run commands on the server. |
| `agents` | [Agents](#schema-agents) |  | Agent commands by name, for agent and an action's agent to pick from; each gets a bot of its own in the bots plugin. Every enabled plugin's are gathered under the harness plugin's, whose own win. |
| `agent` | `string` or `array of string` |  | This plugin's default agent for its skill and prompt actions, over the project's. |
| `classifiers` | [Classifiers](#schema-classifiers) |  | Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win. |
| `classifier` | `string` or `array of string` |  | This plugin's default classifier for its actions with verdicts, over the project's. |
| `skin` | array of [Skin](#schema-skin) |  | Stylesheets and scripts for fossil's built-in pages. |
| `statuses` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `subsystems` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `types` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `priorities` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `severities` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `resolutions` | `array of string` |  | Ticket statuses to add to the ticket form's choices; tkt init puts any missing ones at the top. Removing one here leaves it on the form. The keys subsystems, types, priorities, severities and resolutions do the same for their fields. |
| `services` | [Services](#schema-services) |  | Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set. |
| `websocket` | [Websocket](#schema-websocket) |  | What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG. |
| `mcp` | [MCP](#schema-mcp) |  | What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled. |
| `site` | [Site](#schema-site) |  | The skin header's logo and home label; tkt init writes them. |
| `docs` | [Docs](#schema-docs) |  | Docs |

<p class="schema-def"><a id="schema-requires"></a>Requires</p>

What an enabled plugin needs from the host, checked by its command, tkt init and tkt start.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `strict` | `boolean` | `false` | Fail when a requirement is unmet, rather than warn. |
| `tools` | `array of string` |  | Commands that must be on PATH. |
| `assert` | `array of string` |  | Shell commands that must succeed, run from the tracker's folder. |

<p class="schema-def"><a id="schema-menu-entry"></a>Menu entry</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `label` *(required)* | `string` |  | The entry's name; shown as text when there is no icon. |
| `icon` | `string` |  | A tabler icon name, as tabler.io/icons shows them. |
| `tooltip` | `string` |  | The hover text; defaults to the label. |
| `url` | `string` |  | Where it goes; defaults to the plugin's own page. One starting with / is under the tracker's root. |
| `cap` | `string` |  | Fossil capability letters; any one of them shows the entry. |
| `group` | `string` |  | Entries sharing a group, from any plugin, go under one dropdown button once there are two of them; new is the built-in group of New Ticket. |
| `section` | `"tickets"` \| `"view"` \| `"site"` |  | Instead of a section of the plugin's own: one of tkt's, which the entry leads. |
| `shy` | `boolean` |  | Hidden until the period key shows shy elements, for lab and debugging entries; a dropdown of shy entries alone is shy too. |
| `enabled` | `boolean` | `true` | false drops this record after the layers merge, so a nearer file can remove an inherited one. |

<p class="schema-def"><a id="schema-shortcut"></a>Shortcut</p>

One of:

- **Option**: requires `url`
- **Option**: requires `call`
- **Option**: requires `group`

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `key` *(required)* | `string` |  | The key as the browser names it, such as k, ? or /. |
| `url` | `string` |  | Clicks the page's link whose path, and query when given, ends with this; the key does nothing on a page without one. |
| `call` | `string` |  | A function to run: a bare name is a tkt.ui function, a dotted one a path under tkt, such as session.open. |
| `group` | `string` |  | A main menu group to open, by its key, with the focus on its first entry; a group of one entry has its link focused. |
| `label` | `string` |  | A word or two for the footer and the toast; the link's label, or else the url or call, when left out. |
| `hint` | `string` |  | A line under the label in the key reference. |

<p class="schema-def"><a id="schema-menu-groups"></a>Menu groups</p>

Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | [Menu group](#schema-menu-group) |  | Menu group |

<p class="schema-def"><a id="schema-action"></a>Action</p>

One of:

- **Command**: requires `command`
- **Skill**: requires `skill`
- **Prompt**: requires `prompt`
- **Script**: requires `script`
- **Batch**: requires `each`
- **Disabled**: requires `enabled`; `enabled` is `false`

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `name` *(required)* | `string` |  | Lowercase letters, digits and dashes; part of the url. |
| `label` | `string` |  | The button text; defaults to the name. |
| `command` | `string` or `array of string` |  | A line of bash, or a list of arguments run without a shell. {ticket}, {repo} and {tkt} are filled in; one using {ticket} makes a ticket action. |
| `skill` | `array of string` |  | Instead of a command: the words after /tkt {ticket}, run by the agent. |
| `prompt` | `string` |  | Instead of a command: a prompt for the agent, given whole as its {prompt}. {ticket}, {repo}, {tkt} and a plugin's context are filled in; one using {ticket} makes a ticket action. |
| `script` | `string` |  | Instead of a command: the body of an async javascript function run in the browser, needing the jsonrpc plugin. It is given tkt (the tkt methods, such as tkt.set({id, status})), rpc (window.tktRpc), ticket (the ticket id or an empty string) and ctx (a plugin's context, such as ctx.board). A string it returns is shown as a toast. |
| `scope` | `"auto"` \| `"ticket"` \| `"project"` \| `"plugin"` \| `"wiki"` \| `"template"` \| `"instance"` | `"auto"` | Where the action belongs: ticket needs a ticket id and shows on ticket pages; project shows on the actions page; plugin is shown by the plugin that defines it, which passes its own context, such as {board}; auto is ticket when the command uses {ticket}, the script uses ticket, or the action is a skill, else project. |
| `comment` | `boolean` | `false` | Post the exit code and the end of the log to the ticket the run started from. |
| `agent` | `string` |  | For a skill or prompt: the agent to run it, by name from agents, instead of the default. |
| `classifier` | `string` |  | For a skill or prompt with verdicts: the classifier to run it, by name from classifiers, instead of the default. |
| `input` | `string` |  | For a skill or prompt: a line of bash whose output the agent reads on stdin, such as tkt show {ticket}. |
| `verdicts` | `array of string` |  | For a skill or prompt: the words it may answer with. It runs with the classifier when one resolves, else the agent; the answer is held to them, and the run reports which one it gave. |
| `each` | `string` |  | Instead of a command: a ticket action, by name, to run for each of the tickets given as context tickets. The batch is a project or plugin action. |
| `parallel` | `integer` | `1` | For a batch: how many tickets run at a time. |
| `lane` | `string` |  | For a batch shown by kanban: the lane whose tickets it takes. The button shows only on boards with that lane. |
| `moves` | [Moves](#schema-moves) |  | For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends. |
| `icon` | `string` |  | A tabler icon name, as tabler.io/icons shows them. |
| `enabled` | `boolean` | `true` | false drops this record after the layers merge, so a nearer file can remove an inherited one. |

<p class="schema-def"><a id="schema-agents"></a>Agents</p>

Agent commands by name, for agent and an action's agent to pick from; each gets a bot of its own in the bots plugin. Every enabled plugin's are gathered under the harness plugin's, whose own win.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | `string` or `array of string` |  | A coding agent run with {prompt}: a line of bash, or a list of arguments run without a shell. {schema}, when present, gets a JSON Schema of the action's verdicts; without it, the prompt asks for a VERDICT line instead. |

<p class="schema-def"><a id="schema-classifiers"></a>Classifiers</p>

Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | `string` or `array of string` |  | A model run with {prompt} that answers only through {schema}, a JSON Schema of the action's verdicts: a line of bash, or a list of arguments run without a shell. |

<p class="schema-def"><a id="schema-skin"></a>Skin</p>

Files added to fossil's built-in pages. A plugin's own pages link their files themselves.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `pages` *(required)* | `array of string` |  | Fossil page names, such as chat, or * for every page. Never ext, where plugins' own pages live. |
| `css` | array of `string` |  | Paths under the plugin's web folder. |
| `js` | array of `string` |  | Paths under the plugin's web folder, loaded deferred. |
| `enabled` | `boolean` | `true` | false drops this record after the layers merge, so a nearer file can remove an inherited one. |

<p class="schema-def"><a id="schema-services"></a>Services</p>

Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | [Service](#schema-service) |  | Service |

<p class="schema-def"><a id="schema-websocket"></a>Websocket</p>

What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `description` | `string` |  | Description |
| `args` | `array of string` |  | Args the hub's demo opens the socket with, one card each; an empty one opens it with none. |

<p class="schema-def"><a id="schema-mcp"></a>MCP</p>

What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `prompts` | [Prompts](#schema-prompts) |  | Prompts the gateway serves as <plugin>.<name>, each an @ reference: a file, its {plugin_dir} filled in and a relative path taken from the plugin's folder, or a src urn such as @github:owner/repo[@hash]:path for a public file, cached by tkt init and read from the cache after that. Without a hash the default branch is read. |

<p class="schema-def"><a id="schema-site"></a>Site</p>

The skin header's logo and home label; tkt init writes them.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `logo` | [Logo](#schema-logo) |  | Logo |
| `home` | [Home](#schema-home) |  | Home |

<p class="schema-def"><a id="schema-docs"></a>Docs</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `base_url` | `string` |  | Where the tkt docs site is served; plugman links each plugin's docs page under it. |

<p class="schema-def"><a id="schema-menu-group"></a>Menu group</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `label` | `string` |  | Defaults to the key, capitalized. |
| `icon` | `string` |  | A tabler icon name, as tabler.io/icons shows them. |
| `members` | `array of string` |  | Fossil's own menu entries this group takes in, by label. |

<p class="schema-def"><a id="schema-moves"></a>Moves</p>

For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | `string` |  |  |

<p class="schema-def"><a id="schema-service"></a>Service</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `label` | `string` |  | Label |
| `description` | `string` |  | Markdown. |
| `enabled` | `boolean` | `true` | false drops this record after the layers merge, so a nearer file can remove an inherited one. |
| `type` | `"managed"` \| `"monitored"` |  | managed: tkt starts and stops it with its cmd. monitored: tkt only checks it. Defaults to managed when cmd is set. |
| `port` | `integer` or `string` |  | A port, or {port}+N for an offset from tkt's own port. |
| `cmd` | `array of string` |  | The command a managed service runs. |
| `env` | [Environment](#schema-environment) |  | Set for its command; {port} is filled in. |
| `health` | `string` |  | An http path on its port that answers while it is up. |

<p class="schema-def"><a id="schema-prompts"></a>Prompts</p>

Prompts the gateway serves as <plugin>.<name>, each an @ reference: a file, its {plugin_dir} filled in and a relative path taken from the plugin's folder, or a src urn such as @github:owner/repo[@hash]:path for a public file, cached by tkt init and read from the cache after that. Without a hash the default branch is read.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | `string` |  |  |

<p class="schema-def"><a id="schema-logo"></a>Logo</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `icon` | `string` |  | A tabler icon name, as tabler.io/icons shows them. |
| `thinking` | `string` |  | Shown in place of the icon while something is working. |
| `link` | `string` |  | Where the logo goes; one starting with / is under the tracker's root. Ignored when group is set. |
| `group` | `string` or `array of string` |  | Menu entries and groups gathered into a dropdown under the logo, in this order: a group's key or an entry's label. |

<p class="schema-def"><a id="schema-home"></a>Home</p>

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| `label` | `string` |  | Beside the logo; {project_name} is filled in. |

<p class="schema-def"><a id="schema-environment"></a>Environment</p>

Set for its command; {port} is filled in.

| Property | Type | Default | Description |
| --- | --- | --- | --- |
| *any name* | `string` |  |  |

</div>


<details><summary>tkt.schema.json</summary>

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "UI plugin",
  "description": "The ui plugin's part of tkt config: plugins.ui, over the plugin schema all plugins share.",
  "$ref": "../plugman/tkt.schema.json#/$defs/plugin",
  "x-defaultProperties": [
    "menu",
    "site",
    "docs"
  ],
  "properties": {
    "site": {
      "title": "Site",
      "description": "The skin header's logo and home label; tkt init writes them.",
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "logo": {
          "$ref": "#/$defs/logo"
        },
        "home": {
          "title": "Home",
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "label": {
              "title": "Label",
              "description": "Beside the logo; {project_name} is filled in.",
              "type": "string"
            }
          }
        }
      }
    },
    "docs": {
      "title": "Docs",
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "base_url": {
          "title": "Base url",
          "description": "Where the tkt docs site is served; plugman links each plugin's docs page under it.",
          "type": "string",
          "format": "uri"
        }
      }
    }
  },
  "$defs": {
    "logo": {
      "title": "Logo",
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "icon": {
          "$ref": "../plugman/tkt.schema.json#/$defs/icon",
          "title": "Icon"
        },
        "thinking": {
          "$ref": "../plugman/tkt.schema.json#/$defs/icon",
          "title": "Thinking icon",
          "description": "Shown in place of the icon while something is working."
        },
        "link": {
          "title": "Link",
          "description": "Where the logo goes; one starting with / is under the tracker's root. Ignored when group is set.",
          "type": "string"
        },
        "group": {
          "title": "Group",
          "description": "Menu entries and groups gathered into a dropdown under the logo, in this order: a group's key or an entry's label.",
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[A-Za-z0-9 _-]+$"
            },
            {
              "type": "array",
              "items": {
                "type": "string",
                "pattern": "^[A-Za-z0-9 _-]+$"
              }
            }
          ]
        }
      }
    }
  }
}
```

</details>
</details>

[^schema]: [plugins/ui/tkt.schema.json](https://github.com/mattvonrocketstein/tkt/blob/main/plugins/ui/tkt.schema.json)


## How it loads

The skin loads `ui.css` and `ui.js` on every page, fossil's and plugins' alike, before a page's own scripts, so a plugin's script can call `tkt.ui` directly.

## API

Both `tkt.ui` and `tktUi` name the same object.

- `tkt.ui.modal(className)` returns a `<dialog>` that is already in the page and closes when you click its backdrop. Fill it with `replaceChildren`, then open it with `showModal()`. The kanban ticket preview uses it.
- `tkt.ui.react()` loads the shared React on first call and resolves to `{React, ReactDOM, createRoot, jsxRuntime, html}`, where `html` is htm bound to React, so pages need no JSX build. Nothing is fetched until a page calls it, so pages without React pay nothing. A plugin bundle that imports React should use this copy, so the page has only one React.
- `tkt.ui.thinking(on)` swaps the site logo, the octahedron left of the page title, for a pulsing icosahedron while a page works. `thinking(false)` puts it back, `thinking(true)` forces it on, and calling it with no argument flips it. It returns whether it's now on.
- `tkt.ui.pulse(id, on)` makes the element with that id pulse gently, in opacity and scale. The arguments work as for `thinking`, and it returns whether the element now pulses. With reduced motion, it fades only.
- Tabbed cards need only markup; ui.js wires them on every page.
  - Put `<span class="tkt-tabs" role="tablist">` in the card's label, holding one `<a href="#name" class="tkt-tab" role="tab" data-tab="name">` per tab. Mark the tab shown by default with `data-tab-default`, and with `tkt-tab-active` and `aria-selected="true"`.
  - In the card's body, give each tab a `<div class="tkt-tab-panel" data-tab="name">`. Render every panel but the default one `hidden`, so nothing flashes before the script runs.
  - Anything else in the card with `data-tab-for="name"`, such as a control in the label, shows only while that tab is active. Hide it at first too unless it belongs to the default tab.
  - Clicking a tab shows it and puts its name in the URL hash, or clears the hash for the default tab. A hash naming a tab opens it on load and on `hashchange`, so a plain `#name` link reaches it.
  - `tkt.ui.tab(card, name)` shows a tab from script, where `card` is the card, an element in it, or an id. With no `name` it shows the default. It returns the name of the tab now shown, and the card fires a bubbling `tkt-tab` event with `detail.tab`.
  - A tab without `data-tab` is a plain link to another page, styled as a tab and left alone by the script. Mark the current page's one `tkt-tab-active`. Kanban's board tabs work this way.
  - A tab row with `data-more="url"` hides the tabs that don't fit the label, keeping the active one, and ends with a `( More )` link to `url`. It refits on resize, and `tkt.ui.fitTabs()` refits it from script.
  - The card's copy control copies only the shown panel, since it copies the body's visible text.
- `tkt.ui.script(src)` adds a script to the page once per `src` and resolves when it has run.
- `tkt.ui.poll(url, onTick, opts)` fetches JSON from `url` every `opts.interval` milliseconds (2000 by default) and passes each reply to `onTick`.
  - It stops when `opts.until(data)` returns true, when `onTick` returns `false`, or when you call `stop()`. By default `until` stops once the reply's `running` field is `false`, which fits the actions plugin's job status.
  - A fetch that fails, or replies with an HTTP error, is tried again, waiting twice as long after each failure in a row. After `opts.tries` failures in a row (5 by default) it gives up.
  - It returns `{stop, done}`. `done` is a promise that resolves to the last reply, or rejects with the last error if it gave up.
- `tkt.ui.modalHeader(dialog, title, opts)` returns a modal's header row: the nodes in `opts.lead`, then the `title` element filling the row, then an external-link icon to `opts.href` (labelled `opts.hrefLabel`) when given, then a close button. The kanban preview builds its header with it.
- `tkt.ui.iconButton(name, label, href)` returns a borderless button showing one icon, with `label` as its tooltip. With `href` it's a link instead. It resets the skin's button box so it lines up with text.
- `tkt.ui.icon(name)` returns a `<span>` that draws a Tabler outline icon in the text colour, so it follows the theme.
- `tkt.ui.copy(text)` copies text and resolves to `true` once it's on the clipboard. Call it from a click.
- `tkt.ui.copyButton(text, label)` returns a clipboard button that copies `text` and shows a check for a moment. `text` can be a function, called at click time. A failed copy shows a `danger` toast. The kanban preview uses it for the ticket id.
- `tkt.ui.progress(value, max, opts)` returns `{el, set}`: a slim rounded bar whose fill shows `value` out of `max`, with the count (`3 / 7`) centred inside. Call `set(value, max)` to update it; `max` may be left out. `opts.label(value, max)` formats the count, `opts.title` labels it for screen readers, and `opts.className` adds a class. The fill turns green when full; set `--tkt-progress-accent` to change its colour.
- `tkt.ui.toast(msg, config, duration)` shows a notice in a stack, by default at the bottom right. `msg` is text, or an element such as one holding a link.
  - `config` is a variant name (`info`, `success`, `warning` or `danger`), or an object with `variant`, `duration` and `position`.
  - `position` is `top-` or `bottom-` followed by `left`, `center` or `right`. Each position keeps its own stack, with the newest toast nearest the edge.
  - `duration` is in milliseconds and defaults to 4000. A duration of 0 keeps the toast up until its close button is clicked. Hovering over a toast pauses its timer.
  - It returns `{el, dismiss}`.
  - The card follows the page theme and is slightly see-through. Its variant shows only as a muted colour on its left edge and on its Tabler icon.
- On a ticket list, a report or a kanban board, pressing `n` outside a text field opens the new-ticket page, for anyone allowed to file one.
- Elements classed `shy` stay hidden until the period key is pressed outside a text field, which shows them for the rest of the browser tab's visit; pressing it again hides them. `tkt.ui.toggleShy()` does the same. A plugin's menu entry with `"shy": true` is shy, as is a dropdown of shy entries alone.

<a id="gamja"></a>

## gamja

Consoles, notebooks and chat frames are all gamja[^gamja], an IRC web client, patched and built from `src/gamja` into `web/vendor/gamja`. It can be stripped down to a bare stream of lines or a nav list, or stacked up into a console the page answers, a markdown notebook, or a full client on the irc plugin's server[^ergo].

```js
tkt.irc.console({ into: card, channel: '#echo', handle: line => line.toUpperCase() });
tkt.ui.notebook({ into: card, branches: [...] });
tkt.ui.chat('#tkt', { irc: '/ext/tkt/plugin/session', nick: 'guest' });
```

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/console-light.png"><img src="../../docs/img/shots/console-light.png" width="390" alt="Console"></a><br><sub>Console</sub></td><td align="center"><a href="../../docs/img/shots/notebook-dark.png"><img src="../../docs/img/shots/notebook-dark.png" width="390" alt="Notebook, dark"></a><br><sub>Notebook, dark</sub></td></tr>
</table>

## Demo content

`tkt init --demo` adds three demo tickets, tagged `demo`, that show how a ticket page renders diagrams: a pikchr diagram, a pikchr state diagram, and a mermaid mindmap. Each says it isn't real work. They start in WIP, Review and Open, so they spread over [kanban](https://mattvonrocketstein.github.io/tkt/plugins/kanban/)'s Demo board. They're added on every `--demo` run and never by a plain `tkt init`. The text is in [templates/](templates/).

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/detail-pikchr-light.png"><img src="../../docs/img/shots/detail-pikchr-light.png" width="260" alt="Pikchr diagram"></a><br><sub>Pikchr diagram</sub></td><td align="center"><a href="../../docs/img/shots/detail-mermaid-light.png"><img src="../../docs/img/shots/detail-mermaid-light.png" width="260" alt="Mermaid mindmap"></a><br><sub>Mermaid mindmap</sub></td><td align="center"><a href="../../docs/img/shots/detail-mermaid-state-dark.png"><img src="../../docs/img/shots/detail-mermaid-state-dark.png" width="260" alt="Mermaid state diagram"></a><br><sub>Mermaid state diagram</sub></td></tr>
</table>

## Look and feel

> **Screenshots:** every page in the [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/) is drawn with this skin and these components, in light and dark.

tkt does not use Bootstrap. The base is fossil's **Blitz** skin, which James Moger styled after Gitblit. Blitz in turn is built from:

- Normalize.css[^normalize] 3.0.2, unmodified
- half of a heavily modified Skeleton[^skeleton], without Skeleton's responsive rules

tkt's own skin css sits on top of Blitz. Skeleton has no modal or toast, so these components are written here. They borrow Bootstrap's vocabulary only: the variant names and colours, and the top-right toast stack. They follow tkt's light and dark themes through `html[data-theme]`.

[^normalize]: [necolas.github.io/normalize.css](https://necolas.github.io/normalize.css/)
[^skeleton]: [getskeleton.com](http://getskeleton.com)
[^gamja]: gamja: [codeberg.org/emersion/gamja](https://codeberg.org/emersion/gamja)
[^ergo]: Ergo: [ergo.chat](https://ergo.chat)


<a id="references"></a>
## References

