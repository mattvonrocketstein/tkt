<!-- generated from docs/plugins/kanban.md.j2 by make docs; edit that file instead -->

# kanban

Kanban boards for tickets, with drag and drop between columns.

Not to be confused with [dboard](../dboard/README.md) dashboards, which are also set under `boards`. See also [planner](../planner/README.md) for its planning statuses, and [session](../session/README.md) for a board's channel.

## CLI

- `tkt kanban init [--demo]`

  Set kanban up on this tracker; tkt init runs it, with --demo when given.

- `tkt kanban list [-f default|json | --json]`

  The boards showing now: name, title and lanes.

- `tkt kanban show [-f default|json | --json] <name>`

  A board's lanes and the cards each holds, as its page shows them.

- `tkt kanban where <name> <ticket>`

  Which lane of a board a ticket belongs in now, by the board's own lane rules.

## Web UI

**Kanban** in the menu opens the boards. Dragging a ticket card to another column changes the ticket to match.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/kanban-demo-dark.png"><img src="../../docs/img/shots/kanban-demo-dark.png" width="390" alt="Demo board"></a><br><sub>Demo board</sub></td><td align="center"><video src="../../docs/img/video/kanban-groom-dark.mp4" width="390" controls muted playsinline preload="metadata"></video><br><sub>Groom Board moves started work to WIP</sub></td></tr>
</table>

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:kanban
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method   | Route                                                                                                                              | Summary                                                                                                      |
| -------- | ---------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| GET      | `/kanban/` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                         | The default board: the board named default, else the first; the board index when there are none, or as json. |
| GET      | `/kanban/boards`: `urn:tkt:kanban` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | Every board as a link; its json is each board's brief.                                                       |
| GET      | `/kanban/<path:name>` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>              |                                                                                                              |
| JSON-RPC | `kanban.*`                                                                                                                         | Each method's params are in `rpc.describe`.                                                                  |

<a id="prompts"></a>

## Prompts

This plugin does not contribute [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts).

<a id="roles"></a>

## Roles

This plugin does not contribute [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles).

<a id="tools"></a>

## Tools

This plugin does not contribute [tools](https://mattvonrocketstein.github.io/tkt/plugins/harness/#domain-model).

<a id="actions"></a>

## Actions

Its [actions](https://mattvonrocketstein.github.io/tkt/actions/):

| Action      | Name          | Shows on | Runs  |
| ----------- | ------------- | -------- | ----- |
| Groom Board | `groom-board` |          | steps |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "A **kanban board** of the tracker's tickets: one column per status, cards dragged between columns to change it. Boards are set under `boards`.",
  "init": [
    "demo"
  ],
  "shortcut": [
    {
      "key": "k",
      "url": "/kanban",
      "label": "kanban",
      "hint": "the kanban board of tickets, a column per status"
    }
  ],
  "menu": [
    {
      "label": "Kanban",
      "icon": "layout-kanban"
    }
  ],
  "skin": [
    {
      "pages": [
        "rptview",
        "ticket"
      ],
      "css": [
        "submenu.css"
      ],
      "js": [
        "submenu.js"
      ]
    }
  ],
  "actions": [
    {
      "name": "groom-board",
      "label": "Groom Board",
      "icon": "wand",
      "scope": "plugin",
      "each": "ticket-elaborate",
      "steps": [
        "status"
      ],
      "parallel": 4
    }
  ],
  "urn_actions": [
    {
      "name": "groom-board",
      "label": "Groom Board",
      "icon": "wand",
      "ui": {
        "extends": "kanban.batch",
        "job": "groom-board",
        "lane": "open",
        "moves": {
          "wip": "wip"
        }
      },
      "urn": [
        "urn:tkt:kanban:*"
      ],
      "tags": [
        "submenu"
      ]
    }
  ],
  "boards": {
    "default": {
      "label": "Working",
      "lanes": [
        {
          "name": "open",
          "label": "Open",
          "set": {
            "status": "Open"
          },
          "query": "select tkt_uuid, title, tags from ticket where status in ('Open', 'Verified') order by tkt_mtime desc limit 20"
        },
        {
          "name": "wip",
          "label": "WIP",
          "set": {
            "status": "WIP"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'WIP' order by tkt_mtime desc limit 20"
        },
        {
          "name": "review",
          "label": "Review",
          "set": {
            "status": "Review"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'Review' order by tkt_mtime desc limit 20"
        },
        {
          "name": "done",
          "label": "Done",
          "set": {
            "status": "Closed"
          },
          "query": "select tkt_uuid, title, tags from ticket where status in ('Fixed', 'Tested', 'Closed') order by tkt_mtime desc limit 20"
        }
      ]
    },
    "demo": {
      "label": "Demo",
      "when": "select 1 from ticket where ' ' || tags || ' ' like '% demo %' limit 1",
      "lanes": [
        {
          "name": "open",
          "label": "Open",
          "set": {
            "status": "Open"
          },
          "query": "select tkt_uuid, title, tags from ticket where ' ' || tags || ' ' like '% demo %' and status in ('Open', 'Verified') order by tkt_mtime desc limit 20"
        },
        {
          "name": "wip",
          "label": "WIP",
          "set": {
            "status": "WIP"
          },
          "query": "select tkt_uuid, title, tags from ticket where ' ' || tags || ' ' like '% demo %' and status = 'WIP' order by tkt_mtime desc limit 20"
        },
        {
          "name": "review",
          "label": "Review",
          "set": {
            "status": "Review"
          },
          "query": "select tkt_uuid, title, tags from ticket where ' ' || tags || ' ' like '% demo %' and status = 'Review' order by tkt_mtime desc limit 20"
        },
        {
          "name": "done",
          "label": "Done",
          "set": {
            "status": "Closed"
          },
          "query": "select tkt_uuid, title, tags from ticket where ' ' || tags || ' ' like '% demo %' and status in ('Fixed', 'Tested', 'Closed') order by tkt_mtime desc limit 20"
        }
      ]
    },
    "planning": {
      "label": "Planning",
      "lanes": [
        {
          "name": "backlog",
          "label": "Backlog",
          "set": {
            "status": "Backlog"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'Backlog' order by tkt_mtime desc limit 20"
        },
        {
          "name": "elaboration",
          "label": "Elaboration",
          "set": {
            "status": "Elaboration"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'Elaboration' order by tkt_mtime desc limit 20"
        },
        {
          "name": "grooming",
          "label": "Grooming",
          "set": {
            "status": "Grooming"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'Grooming' order by tkt_mtime desc limit 20"
        },
        {
          "name": "ready",
          "label": "Ready",
          "set": {
            "status": "Open"
          },
          "query": "select tkt_uuid, title, tags from ticket where status = 'Open' order by tkt_mtime desc limit 20"
        }
      ]
    }
  }
}
```

</details>

<a id="schema"></a>

## Schema

The plugin's config schema[^schema]:

<details><summary>Schema reference</summary>

<div class="schema-ref" markdown="1">

<p class="schema-def"><a id="schema-kanban"></a>Kanban plugin</p>

The kanban plugin's part of tkt config: plugins.kanban, over the plugin schema all plugins share.

| Property      | Type                                      | Default | Description                                                                                                                                                                                                                                                                                                                            |
| ------------- | ----------------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `description` | `string`                                  |         | What the plugin is for, in markdown; its page in plugman shows it.                                                                                                                                                                                                                                                                     |
| `init`        | `array of enum (of string)`               |         | What tkt init runs of the plugin's command: init on every init, demo as init --demo on init --demo, build as init --build. A plugin that lists none is not run.                                                                                                                                                                        |
| `main`        | `string`                                  |         | The url of the plugin's main view, which its docs link to; defaults to its own page when a menu entry has no url, else its first menu url.                                                                                                                                                                                             |
| `route`       | `string`                                  |         | The short path the plugin's pages are served at from the site's root, as /w for wiki; defaults to /<name>. It must not be one of fossil's own pages or one of the hub's paths.                                                                                                                                                         |
| `enabled`     | `boolean`                                 | `true`  | Whether the plugin is in use on this tracker.                                                                                                                                                                                                                                                                                          |
| `core`        | `boolean`                                 | `false` | A core plugin cannot be disabled; enabled false is ignored.                                                                                                                                                                                                                                                                            |
| `requires`    | [Requires](#schema-requires)              |         | What an enabled plugin needs from the host, checked by its command, tkt init and tkt start.                                                                                                                                                                                                                                            |
| `cli_name`    | `string`                                  |         | The word after tkt that runs this plugin's command; defaults to the plugin's folder name.                                                                                                                                                                                                                                              |
| `kind`        | `string`                                  |         | The kind its urns name, as in urn:tkt:<kind>:<id>; defaults to the plugin's folder name.                                                                                                                                                                                                                                               |
| `urn_browser` | `boolean`                                 | `false` | Whether its kind is a branch of the urn browser.                                                                                                                                                                                                                                                                                       |
| `menu`        | array of [Menu entry](#schema-menu-entry) |         | Menu                                                                                                                                                                                                                                                                                                                                   |
| `shortcut`    | array of [Shortcut](#schema-shortcut)     |         | Keys this plugin owns on every page; tkt init gathers them from all plugins, the first to claim a key winning.                                                                                                                                                                                                                         |
| `sections`    | array of [sections](#schema-sections)     |         | Buttons on each section of a ticket or wiki page: each runs its bot on that section and places the reply there, through session.bot_note.                                                                                                                                                                                              |
| `routes`      | [Routes](#schema-routes)                  |         | Views this plugin's pages give urns of any kind, by kind then view name: a page address with {id} for the urn's id, encoded whole, or {path} for it as a path. A kind's own routes win. src: {symbolist: /ext/tkt/plugin/planner/symbolist?at={id}} routes urn:tkt:src:git::a.py#L3;view=symbolist.                                    |
| `menu_groups` | [Menu groups](#schema-menu-groups)        |         | Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins.                                                                                                                                                                                                                       |
| `actions`     | array of [Action](#schema-action)         |         | Buttons in the web ui that run commands on the server.                                                                                                                                                                                                                                                                                 |
| `agents`      | [Agents](#schema-agents)                  |         | Agent commands by name, for agent and an action's agent to pick from; each gets a bot of its own in the bots plugin. Every enabled plugin's are gathered under the harness plugin's, whose own win.                                                                                                                                    |
| `agent`       | `string` or `array of string`             |         | This plugin's default agent for its skill and prompt actions, over the project's.                                                                                                                                                                                                                                                      |
| `classifiers` | [Classifiers](#schema-classifiers)        |         | Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win.                                                                                                                                                                    |
| `tools`       | [Tools](#schema-tools)                    |         | Settings for harness tools, by tool name. Every enabled plugin's are gathered under the harness plugin's, whose own win.                                                                                                                                                                                                               |
| `classifier`  | `string` or `array of string`             |         | This plugin's default classifier for its actions with verdicts, over the project's.                                                                                                                                                                                                                                                    |
| `skin`        | array of [Skin](#schema-skin)             |         | Stylesheets and scripts for fossil's built-in pages.                                                                                                                                                                                                                                                                                   |
| `fields`      | [Fields](#schema-fields)                  |         | Columns this plugin adds to the ticket table, by name; tkt init writes them into fossil's ticket schema. A name tkt's own table has is ignored.                                                                                                                                                                                        |
| `statuses`    | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `subsystems`  | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `types`       | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `priorities`  | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `severities`  | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `resolutions` | `array of string`                         |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `services`    | [Services](#schema-services)              |         | Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.                                                                                                                                                                                                                                |
| `websocket`   | [Websocket](#schema-websocket)            |         | What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG.                                                                                                                                                                              |
| `mcp`         | [MCP](#schema-mcp)                        |         | What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled.                                                                                                                                                                                                                                            |
| `boards`      | [Boards](#schema-boards)                  |         | Kanban boards, by name; each is a row of lanes.                                                                                                                                                                                                                                                                                        |

<p class="schema-def"><a id="schema-requires"></a>Requires</p>

What an enabled plugin needs from the host, checked by its command, tkt init and tkt start.

| Property  | Type              | Default | Description                                                      |
| --------- | ----------------- | ------- | ---------------------------------------------------------------- |
| `strict`  | `boolean`         | `false` | Fail when a requirement is unmet, rather than warn.              |
| `plugins` | `array of string` |         | Other plugins that must be active.                               |
| `tools`   | `array of string` |         | Commands that must be on PATH.                                   |
| `assert`  | `array of string` |         | Shell commands that must succeed, run from the tracker's folder. |

<p class="schema-def"><a id="schema-menu-entry"></a>Menu entry</p>

| Property             | Type                                | Default | Description                                                                                                                                 |
| -------------------- | ----------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------- |
| `label` *(required)* | `string`                            |         | The entry's name; shown as text when there is no icon.                                                                                      |
| `icon`               | `string`                            |         | A tabler icon name, as tabler.io/icons shows them.                                                                                          |
| `tooltip`            | `string`                            |         | The hover text; defaults to the label.                                                                                                      |
| `url`                | `string`                            |         | Where it goes; defaults to the plugin's own page. One starting with / is under the tracker's root.                                          |
| `cap`                | `string`                            |         | Fossil capability letters; any one of them shows the entry.                                                                                 |
| `group`              | `string`                            |         | Entries sharing a group, from any plugin, go under one dropdown button once there are two of them; new is the built-in group of New Ticket. |
| `section`            | `"tickets"` \| `"view"` \| `"site"` |         | Instead of a section of the plugin's own: one of tkt's, which the entry leads.                                                              |
| `before`             | `string`                            |         | Instead of a section of the plugin's own: just before one of tkt's or fossil's own entries, named by the start of its label.                |
| `shy`                | `boolean`                           |         | Hidden until the period key shows shy elements, for lab and debugging entries; a dropdown of shy entries alone is shy too.                  |
| `enabled`            | `boolean`                           | `true`  | false drops this record after the layers merge, so a nearer file can remove an inherited one.                                               |

<p class="schema-def"><a id="schema-shortcut"></a>Shortcut</p>

One of:

- **Option**: requires `url`
- **Option**: requires `call`
- **Option**: requires `group`

| Property           | Type     | Default | Description                                                                                                          |
| ------------------ | -------- | ------- | -------------------------------------------------------------------------------------------------------------------- |
| `key` *(required)* | `string` |         | The key as the browser names it, such as k, ? or /.                                                                  |
| `url`              | `string` |         | Clicks the page's link whose path, and query when given, ends with this; the key does nothing on a page without one. |
| `call`             | `string` |         | A function to run: a bare name is a tkt.ui function, a dotted one a path under tkt, such as session.open.            |
| `group`            | `string` |         | A main menu group to open, by its key, with the focus on its first entry; a group of one entry has its link focused. |
| `label`            | `string` |         | A word or two for the footer and the toast; the link's label, or else the url or call, when left out.                |
| `hint`             | `string` |         | A line under the label in the key reference.                                                                         |

<p class="schema-def"><a id="schema-sections"></a>sections</p>

| Property            | Type                        | Default | Description                                        |
| ------------------- | --------------------------- | ------- | -------------------------------------------------- |
| `name` *(required)* | `string`                    |         |                                                    |
| `label`             | `string`                    |         |                                                    |
| `icon`              | `string`                    |         | A tabler icon name, as tabler.io/icons shows them. |
| `bot` *(required)*  | `string`                    |         |                                                    |
| `kinds`             | `array of enum (of string)` |         |                                                    |

<p class="schema-def"><a id="schema-routes"></a>Routes</p>

Views this plugin's pages give urns of any kind, by kind then view name: a page address with {id} for the urn's id, encoded whole, or {path} for it as a path. A kind's own routes win. src: {symbolist: /ext/tkt/plugin/planner/symbolist?at={id}} routes urn:tkt:src:git::a.py#L3;view=symbolist.

| Property   | Type                       | Default | Description |
| ---------- | -------------------------- | ------- | ----------- |
| *any name* | [Routes](#schema-routes-2) |         |             |

<p class="schema-def"><a id="schema-menu-groups"></a>Menu groups</p>

Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins.

| Property   | Type                             | Default | Description |
| ---------- | -------------------------------- | ------- | ----------- |
| *any name* | [Menu group](#schema-menu-group) |         | Menu group  |

<p class="schema-def"><a id="schema-action"></a>Action</p>

One of:

- **Command**: requires `command`
- **Skill**: requires `skill`
- **Prompt**: requires `prompt`
- **Script**: requires `script`
- **Batch**: requires `each`
- **Disabled**: requires `enabled`; `enabled` is `false`

| Property            | Type                          | Default     | Description                                                                                                                                                                                                                                                                                                                               |
| ------------------- | ----------------------------- | ----------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name` *(required)* | `string`                      |             | Lowercase letters, digits and dashes; part of the url.                                                                                                                                                                                                                                                                                    |
| `label`             | `string`                      |             | The button text; defaults to the name.                                                                                                                                                                                                                                                                                                    |
| `command`           | `string` or `array of string` |             | A line of bash, or a list of arguments run without a shell. {ticket}, {repo} and {tkt} are filled in; one using {ticket} makes a ticket action.                                                                                                                                                                                           |
| `skill`             | `array of string`             |             | Instead of a command: the words after /tkt {ticket}, run by the agent.                                                                                                                                                                                                                                                                    |
| `prompt`            | `string`                      |             | Instead of a command: a prompt for the agent, given whole as its {prompt}. {ticket}, {repo}, {tkt} and a plugin's context are filled in.                                                                                                                                                                                                  |
| `script`            | `string`                      |             | Instead of a command: the body of an async javascript function run in the browser, needing the jsonrpc plugin. It is given tkt (the tkt methods, such as tkt.set({id, status})), rpc (window.tktRpc), ticket (the ticket id or an empty string) and ctx (a plugin's context, such as ctx.board). A string it returns is shown as a toast. |
| `scope`             | `"project"` \| `"plugin"`     | `"project"` | For an action with no urn: project shows it on the actions page; plugin is shown by the plugin that defines it, which passes its own context, such as {board}.                                                                                                                                                                            |
| `urn`               | `string`                      |             | The tickets, wiki pages or tree paths it shows and runs on, as a urn pattern; an action with one takes no scope. * matches within one segment, a / included, and stops at a colon, a # or a semicolon.                                                                                                                                    |
| `group`             | `string`                      |             | A submenu dropdown to put the action in, as Tools.                                                                                                                                                                                                                                                                                        |
| `shy`               | `boolean`                     |             | Its button stays hidden until the period key shows shy elements.                                                                                                                                                                                                                                                                          |
| `listed`            | `boolean`                     | `true`      | False leaves it out of the submenu; it still runs from a page tool that fronts it, as planner's guess_empties fronts guess-empties.                                                                                                                                                                                                       |
| `hint`              | `string`                      |             | Its submenu entry's tooltip, in place of the job, label and page.                                                                                                                                                                                                                                                                         |
| `tags`              | `array of string`             |             | Words its submenu entry carries in data-tags, for css to style it by.                                                                                                                                                                                                                                                                     |
| `comment`           | `boolean`                     | `false`     | Post the exit code and the end of the log to the ticket the run started from.                                                                                                                                                                                                                                                             |
| `agent`             | `string`                      |             | For a skill or prompt: the agent to run it, by name from agents, instead of the default.                                                                                                                                                                                                                                                  |
| `classifier`        | `string`                      |             | For a skill or prompt with verdicts: the classifier to run it, by name from classifiers, instead of the default.                                                                                                                                                                                                                          |
| `input`             | `string`                      |             | For a skill or prompt: a line of bash whose output the agent reads on stdin, such as tkt show {ticket}.                                                                                                                                                                                                                                   |
| `verdicts`          | `array of string`             |             | For a skill or prompt: the words it may answer with. It runs with the classifier when one resolves, else the agent; the answer is held to them, and the run reports which one it gave.                                                                                                                                                    |
| `rpc`               | `string`                      |             | Instead of a command: a plugin's json-rpc method, as plugin.method, called with the context as its params. What it writes to stderr is the job's log; its reply is the job's result.                                                                                                                                                      |
| `params`            | `object`                      |             | An rpc action's own params, which its ticket's id, as ticket, and then its context go over.                                                                                                                                                                                                                                               |
| `timeout`           | `integer`                     |             | Seconds a job may run before it is ended, with everything it started.                                                                                                                                                                                                                                                                     |
| `each`              | `string`                      |             | Instead of a command: a ticket action, by name, to run for each of the tickets given as context tickets. The batch is a project or plugin action.                                                                                                                                                                                         |
| `parallel`          | `integer`                     | `1`         | For a batch: how many tickets run at a time.                                                                                                                                                                                                                                                                                              |
| `lane`              | `string`                      |             | For a batch shown by kanban: the lane whose tickets it takes. The button shows only on boards with that lane.                                                                                                                                                                                                                             |
| `moves`             | [Moves](#schema-moves)        |             | For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends.                                                                                                                                                                                                                             |
| `icon`              | `string`                      |             | A tabler icon name, as tabler.io/icons shows them.                                                                                                                                                                                                                                                                                        |
| `enabled`           | `boolean`                     | `true`      | false drops this record after the layers merge, so a nearer file can remove an inherited one.                                                                                                                                                                                                                                             |

<p class="schema-def"><a id="schema-agents"></a>Agents</p>

Agent commands by name, for agent and an action's agent to pick from; each gets a bot of its own in the bots plugin. Every enabled plugin's are gathered under the harness plugin's, whose own win.

| Property   | Type                          | Default | Description                                                                                                                                                                                                                |
| ---------- | ----------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| *any name* | `string` or `array of string` |         | A coding agent run with {prompt}: a line of bash, or a list of arguments run without a shell. {schema}, when present, gets a JSON Schema of the action's verdicts; without it, the prompt asks for a VERDICT line instead. |

<p class="schema-def"><a id="schema-classifiers"></a>Classifiers</p>

Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win.

| Property   | Type                          | Default | Description                                                                                                                                                       |
| ---------- | ----------------------------- | ------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| *any name* | `string` or `array of string` |         | A model run with {prompt} that answers only through {schema}, a JSON Schema of the action's verdicts: a line of bash, or a list of arguments run without a shell. |

<p class="schema-def"><a id="schema-tools"></a>Tools</p>

Settings for harness tools, by tool name. Every enabled plugin's are gathered under the harness plugin's, whose own win.

| Property   | Type                     | Default | Description |
| ---------- | ------------------------ | ------- | ----------- |
| *any name* | [Tools](#schema-tools-2) |         |             |

<p class="schema-def"><a id="schema-skin"></a>Skin</p>

Files added to fossil's built-in pages. A plugin's own pages link their files themselves.

| Property             | Type              | Default | Description                                                                                     |
| -------------------- | ----------------- | ------- | ----------------------------------------------------------------------------------------------- |
| `pages` *(required)* | `array of string` |         | Fossil page names, such as chat, or * for every page. Never ext, where plugins' own pages live. |
| `css`                | array of `string` |         | Paths under the plugin's web folder.                                                            |
| `js`                 | array of `string` |         | Paths under the plugin's web folder, loaded deferred.                                           |
| `enabled`            | `boolean`         | `true`  | false drops this record after the layers merge, so a nearer file can remove an inherited one.   |

<p class="schema-def"><a id="schema-fields"></a>Fields</p>

Columns this plugin adds to the ticket table, by name; tkt init writes them into fossil's ticket schema. A name tkt's own table has is ignored.

| Property   | Type                       | Default | Description |
| ---------- | -------------------------- | ------- | ----------- |
| *any name* | [Fields](#schema-fields-2) |         |             |

<p class="schema-def"><a id="schema-services"></a>Services</p>

Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.

| Property   | Type                       | Default | Description |
| ---------- | -------------------------- | ------- | ----------- |
| *any name* | [Service](#schema-service) |         | Service     |

<p class="schema-def"><a id="schema-websocket"></a>Websocket</p>

What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG.

| Property      | Type              | Default | Description                                                                                |
| ------------- | ----------------- | ------- | ------------------------------------------------------------------------------------------ |
| `description` | `string`          |         | Description                                                                                |
| `args`        | `array of string` |         | Args the hub's demo opens the socket with, one card each; an empty one opens it with none. |

<p class="schema-def"><a id="schema-mcp"></a>MCP</p>

What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled.

| Property  | Type                       | Default | Description                                                                                                                                                                                                                                                                                                                           |
| --------- | -------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `prompts` | [Prompts](#schema-prompts) |         | Prompts the gateway serves as <plugin>.<name>, each an @ reference: a file, its {plugin_dir} filled in and a relative path taken from the plugin's folder, or a src urn such as @github:owner/repo\[@hash\]:path for a public file, cached by tkt init and read from the cache after that. Without a hash the default branch is read. |

<p class="schema-def"><a id="schema-boards"></a>Boards</p>

Kanban boards, by name; each is a row of lanes.

| Property   | Type                   | Default | Description |
| ---------- | ---------------------- | ------- | ----------- |
| *any name* | [Board](#schema-board) |         | Board       |

<p class="schema-def"><a id="schema-routes-2"></a>Routes</p>

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

<p class="schema-def"><a id="schema-menu-group"></a>Menu group</p>

| Property  | Type              | Default | Description                                              |
| --------- | ----------------- | ------- | -------------------------------------------------------- |
| `label`   | `string`          |         | Defaults to the key, capitalized.                        |
| `icon`    | `string`          |         | A tabler icon name, as tabler.io/icons shows them.       |
| `members` | `array of string` |         | Fossil's own menu entries this group takes in, by label. |

<p class="schema-def"><a id="schema-moves"></a>Moves</p>

For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

<p class="schema-def"><a id="schema-tools-2"></a>Tools</p>

| Property | Type                          | Default | Description                                                                                   |
| -------- | ----------------------------- | ------- | --------------------------------------------------------------------------------------------- |
| `agent`  | `string` or `array of string` |         | The agent that runs this tool when an instruction names none, over the tool's own preference. |

<p class="schema-def"><a id="schema-fields-2"></a>Fields</p>

| Property      | Type                                | Default  | Description |
| ------------- | ----------------------------------- | -------- | ----------- |
| `type`        | `"TEXT"` \| `"INTEGER"` \| `"REAL"` | `"TEXT"` |             |
| `description` | `string`                            |          |             |

<p class="schema-def"><a id="schema-service"></a>Service</p>

| Property      | Type                               | Default | Description                                                                                                        |
| ------------- | ---------------------------------- | ------- | ------------------------------------------------------------------------------------------------------------------ |
| `label`       | `string`                           |         | Label                                                                                                              |
| `description` | `string`                           |         | Markdown.                                                                                                          |
| `enabled`     | `boolean`                          | `true`  | false drops this record after the layers merge, so a nearer file can remove an inherited one.                      |
| `type`        | `"managed"` \| `"monitored"`       |         | managed: tkt starts and stops it with its cmd. monitored: tkt only checks it. Defaults to managed when cmd is set. |
| `port`        | `integer` or `string`              |         | A port, or {port}+N for an offset from tkt's own port.                                                             |
| `cmd`         | `array of string`                  |         | The command a managed service runs.                                                                                |
| `env`         | [Environment](#schema-environment) |         | Set for its command; {port} is filled in.                                                                          |
| `health`      | `string`                           |         | An http path on its port that answers while it is up.                                                              |

<p class="schema-def"><a id="schema-prompts"></a>Prompts</p>

Prompts the gateway serves as <plugin>.<name>, each an @ reference: a file, its {plugin_dir} filled in and a relative path taken from the plugin's folder, or a src urn such as @github:owner/repo\[@hash\]:path for a public file, cached by tkt init and read from the cache after that. Without a hash the default branch is read.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

<p class="schema-def"><a id="schema-board"></a>Board</p>

| Property             | Type                          | Default | Description                                                                       |
| -------------------- | ----------------------------- | ------- | --------------------------------------------------------------------------------- |
| `label`              | `string`                      |         | The board's heading; defaults to the name.                                        |
| `when`               | `string`                      |         | A read-only sql select on the tracker; the board shows only while it finds a row. |
| `lanes` *(required)* | array of [Lane](#schema-lane) |         | Left to right.                                                                    |

<p class="schema-def"><a id="schema-environment"></a>Environment</p>

Set for its command; {port} is filled in.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

<p class="schema-def"><a id="schema-lane"></a>Lane</p>

One of:

- **Status**: requires `status`
- **Query**: requires `query`
- **Disabled**: requires `enabled`; `enabled` is `false`

| Property            | Type                                 | Default | Description                                                                                                                                                                                                  |
| ------------------- | ------------------------------------ | ------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `name` *(required)* | `string`                             |         | Lowercase letters, digits and dashes; unique in its board.                                                                                                                                                   |
| `label`             | `string`                             |         | The lane's heading; defaults to the name.                                                                                                                                                                    |
| `status`            | `array of string`                    |         | Tickets with any of these statuses show in the lane; a card dropped here takes the first.                                                                                                                    |
| `query`             | `string`                             |         | Instead of statuses: a read-only sql select on the tracker, as tkt sql --json runs it: one row per card, with a tkt_uuid column; its other columns become the card's fields.                                 |
| `set`               | [Set on drop](#schema-set-on-drop)   |         | The fields a card dropped here takes, each written as tkt set writes it; a lane of statuses defaults to its first status, and a lane that sets nothing refuses drops.                                        |
| `tags`              | [Tags on drop](#schema-tags-on-drop) |         | For a board whose lanes are tags: the tags a card dropped here gains and the ones it loses, usually the other lanes' tags. The ticket's other tags are kept, and the result is written as tkt tag writes it. |
| `enabled`           | `boolean`                            | `true`  | false drops this record after the layers merge, so a nearer file can remove an inherited one.                                                                                                                |

<p class="schema-def"><a id="schema-set-on-drop"></a>Set on drop</p>

The fields a card dropped here takes, each written as tkt set writes it; a lane of statuses defaults to its first status, and a lane that sets nothing refuses drops.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

<p class="schema-def"><a id="schema-tags-on-drop"></a>Tags on drop</p>

For a board whose lanes are tags: the tags a card dropped here gains and the ones it loses, usually the other lanes' tags. The ticket's other tags are kept, and the result is written as tkt tag writes it.

| Property | Type              | Default | Description |
| -------- | ----------------- | ------- | ----------- |
| `add`    | `array of string` |         | Add         |
| `remove` | `array of string` |         | Remove      |

</div>

<details><summary>tkt.schema.json</summary>

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Kanban plugin",
  "description": "The kanban plugin's part of tkt config: plugins.kanban, over the plugin schema all plugins share.",
  "$ref": "../plugman/tkt.schema.json#/$defs/plugin",
  "x-defaultProperties": [
    "enabled",
    "menu",
    "boards"
  ],
  "properties": {
    "boards": {
      "title": "Boards",
      "description": "Kanban boards, by name; each is a row of lanes.",
      "type": "object",
      "propertyNames": {
        "pattern": "^[a-z0-9\\-]+$"
      },
      "additionalProperties": {
        "$ref": "#/$defs/board"
      }
    }
  },
  "$defs": {
    "board": {
      "title": "Board",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "lanes"
      ],
      "x-defaultProperties": [
        "label",
        "lanes"
      ],
      "properties": {
        "label": {
          "title": "Label",
          "description": "The board's heading; defaults to the name.",
          "type": "string"
        },
        "when": {
          "title": "When",
          "description": "A read-only sql select on the tracker; the board shows only while it finds a row.",
          "type": "string",
          "pattern": "^\\s*([Ss][Ee][Ll][Ee][Cc][Tt]|[Ww][Ii][Tt][Hh])\\s",
          "x-format": "textarea"
        },
        "lanes": {
          "title": "Lanes",
          "description": "Left to right.",
          "type": "array",
          "items": {
            "$ref": "#/$defs/lane"
          }
        }
      }
    },
    "lane": {
      "title": "Lane",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name"
      ],
      "x-defaultProperties": [
        "name",
        "label"
      ],
      "x-switcherInput": "select-inline",
      "oneOf": [
        {
          "title": "Lane",
          "x-switcherTitle": "Status",
          "required": [
            "status"
          ],
          "not": {
            "required": [
              "query"
            ]
          },
          "default": {
            "name": "new-lane",
            "label": "New lane",
            "status": [
              "Open"
            ]
          }
        },
        {
          "title": "Lane",
          "x-switcherTitle": "Query",
          "required": [
            "query"
          ],
          "not": {
            "required": [
              "status"
            ]
          }
        },
        {
          "title": "Lane",
          "x-switcherTitle": "Disabled",
          "properties": {
            "enabled": {
              "const": false
            }
          },
          "required": [
            "enabled"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "status"
                ]
              },
              {
                "required": [
                  "query"
                ]
              }
            ]
          }
        }
      ],
      "properties": {
        "name": {
          "title": "Name",
          "description": "Lowercase letters, digits and dashes; unique in its board.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "label": {
          "title": "Label",
          "description": "The lane's heading; defaults to the name.",
          "type": "string"
        },
        "status": {
          "title": "Status",
          "description": "Tickets with any of these statuses show in the lane; a card dropped here takes the first.",
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "string",
            "minLength": 1
          }
        },
        "query": {
          "title": "Query",
          "description": "Instead of statuses: a read-only sql select on the tracker, as tkt sql --json runs it: one row per card, with a tkt_uuid column; its other columns become the card's fields.",
          "type": "string",
          "pattern": "^\\s*([Ss][Ee][Ll][Ee][Cc][Tt]|[Ww][Ii][Tt][Hh])\\s",
          "x-format": "textarea"
        },
        "set": {
          "title": "Set on drop",
          "description": "The fields a card dropped here takes, each written as tkt set writes it; a lane of statuses defaults to its first status, and a lane that sets nothing refuses drops.",
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z_]+$"
          },
          "additionalProperties": {
            "type": "string",
            "minLength": 1
          }
        },
        "tags": {
          "title": "Tags on drop",
          "description": "For a board whose lanes are tags: the tags a card dropped here gains and the ones it loses, usually the other lanes' tags. The ticket's other tags are kept, and the result is written as tkt tag writes it.",
          "type": "object",
          "additionalProperties": false,
          "properties": {
            "add": {
              "title": "Add",
              "type": "array",
              "uniqueItems": true,
              "items": {
                "type": "string",
                "pattern": "^[A-Za-z0-9_.-]+$"
              }
            },
            "remove": {
              "title": "Remove",
              "type": "array",
              "uniqueItems": true,
              "items": {
                "type": "string",
                "pattern": "^[A-Za-z0-9_.-]+$"
              }
            }
          }
        },
        "enabled": {
          "$ref": "../plugman/tkt.schema.json#/$defs/enabled"
        }
      }
    }
  }
}
```

</details>
</details>

## Boards

Boards are configured under `boards` in [tkt.json](tkt.json). A board with a `when` query is shown only while that query finds a row.

## Demo content

The **Demo** board shows only tickets tagged `demo`, in Open, WIP, Review and Done lanes. `tkt init --demo` adds nine demo tickets spread over all four lanes, tagged `demo kanban`, with titles that start `DEMO:`. The board also shows the demo tickets [ui](https://mattvonrocketstein.github.io/tkt/plugins/ui/) adds. Like other demo content, they're added on every `--demo` run and never by a plain `tkt init`, and the board stays hidden until a ticket tagged `demo` exists.

<a id="references"></a>

## References

[^schema]: [plugins/kanban/tkt.schema.json](https://github.com/mattvonrocketstein/tkt/blob/main/plugins/kanban/tkt.schema.json)
