<!-- generated from docs/plugins/plugman.md.j2 by make docs; edit that file instead -->

# plugman

Inspects a tracker's plugins and turns them on or off, from the command line as `tkt plugins` and on a **Plugins** page in the site menu.

Not to be confused with [services](../services/README.md), which shows the services plugins add and whether each is up.

## CLI

- `tkt plugins list [-f default|json | --json]`

  Every installed plugin: its name, whether it is enabled, then the folder it is found in.

- `tkt plugins show <plugin-name>`

  One plugin's folder, entry files, whether it is enabled, and what it gives the config.

- `tkt plugins homes`

  The folders searched for plugins, in order.

- `tkt plugins enable <plugin-name>`

  Set the plugin's enabled to true in the project's config.

- `tkt plugins disable <plugin-name>`

  Set the plugin's enabled to false in the project's config.

A plugin counts as enabled unless the merged config sets its `enabled` to `false`. See [Plugin folders](https://mattvonrocketstein.github.io/tkt/config/#plugin-folders) for how tkt finds plugins.

## Web UI

**Plugins** in the admin menu opens the landing page. The landing page lists each plugin in a report-style table: name, enabled, whether it has a command, a page and its own [jsonrpc](https://mattvonrocketstein.github.io/tkt/plugins/jsonrpc/) methods, and its folder. Each row opens a detail page that shows the plugin's `tkt.json` as a form, beside the json the form would save. The tracker's own `.tkt/tkt.json` has its own row, without its `plugins` part, since each plugin's page covers that. Nothing is saved yet.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:plugman
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                 | Summary                                                                                   |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| GET    | `/plugman/`: `urn:tkt:plugin:plugman` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | Every plugin as a chip, after the tracker's own settings; its json is the plugin listing. |
| POST   | `/plugman/enable`                                                                                                                     |                                                                                           |
| POST   | `/plugman/disable`                                                                                                                    |                                                                                           |
| GET    | `/plugman/<name>` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                     | One plugin's own tkt.json.                                                                |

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

This plugin does not contribute [actions](https://mattvonrocketstein.github.io/tkt/plugins/jobs/#domain-model).

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json): its command name, `tkt plugins`, and its menu entry, for admins only.

```json
{
  "description": "`tkt plugins` for inspecting installed plugins, plus a config editor page.",
  "core": true,
  "init": [
    "init"
  ],
  "cli_name": "plugins",
  "kind": "plugin",
  "menu": [
    {
      "label": "Plugins",
      "icon": "plug",
      "tooltip": "Plugins",
      "cap": "a",
      "group": "core"
    },
    {
      "label": "Config",
      "icon": "settings",
      "tooltip": "Config",
      "url": "/plugman#project-config",
      "cap": "a",
      "group": "project"
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

The plugin's config schema[^schema]:

<details><summary>Schema reference</summary>

<div class="schema-ref" markdown="1">

<p class="schema-def"><a id="schema-plugman"></a>tkt config</p>

A tracker's tkt.json, or a folder of plugins' one; a plugin's own tkt.json is #/$defs/plugin. The plugins/schema wiki page explains each key.

| Property      | Type                              | Default | Description                                                                                                                                                                                                                                                                                                                            |
| ------------- | --------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `agent`       | `string` or `array of string`     |         | The agent skill and prompt actions run by default: a name from agents, or a command holding {prompt}.                                                                                                                                                                                                                                  |
| `classifier`  | `string` or `array of string`     |         | The classifier actions with verdicts run by default: a name from classifiers, or a command holding {prompt} and {schema}. Without one, they run the agent.                                                                                                                                                                             |
| `actions`     | array of [Action](#schema-action) |         | Buttons in the web ui that run commands on the server.                                                                                                                                                                                                                                                                                 |
| `statuses`    | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `subsystems`  | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `types`       | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `priorities`  | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `severities`  | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `resolutions` | `array of string`                 |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `services`    | [Services](#schema-services)      |         | Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.                                                                                                                                                                                                                                |
| `plugins`     | [Plugins](#schema-plugins)        |         | What each plugin adds, by plugin name.                                                                                                                                                                                                                                                                                                 |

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

<p class="schema-def"><a id="schema-services"></a>Services</p>

Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.

| Property   | Type                       | Default | Description |
| ---------- | -------------------------- | ------- | ----------- |
| *any name* | [Service](#schema-service) |         | Service     |

<p class="schema-def"><a id="schema-plugins"></a>Plugins</p>

What each plugin adds, by plugin name.

| Property   | Type                                       | Default | Description                                                                                         |
| ---------- | ------------------------------------------ | ------- | --------------------------------------------------------------------------------------------------- |
| `kanban`   | [Kanban plugin](#schema-kanban-plugin)     |         | The kanban plugin's part of tkt config: plugins.kanban, over the plugin schema all plugins share.   |
| `ircd`     | [IRC server plugin](#schema-kanban-plugin) |         | The ircd plugin's part of tkt config: plugins.ircd, over the plugin schema all plugins share.       |
| `bots`     | [Bots plugin](#schema-kanban-plugin)       |         | The bots plugin's part of tkt config: plugins.bots, over the plugin schema all plugins share.       |
| `ui`       | [UI plugin](#schema-kanban-plugin)         |         | The ui plugin's part of tkt config: plugins.ui, over the plugin schema all plugins share.           |
| `jsonrpc`  | [JSON-RPC plugin](#schema-kanban-plugin)   |         | The jsonrpc plugin's part of tkt config: plugins.jsonrpc, over the plugin schema all plugins share. |
| `harness`  | [Harness plugin](#schema-kanban-plugin)    |         | The harness plugin's part of tkt config: plugins.harness, over the plugin schema all plugins share. |
| *any name* | [Plugin](#schema-kanban-plugin)            |         | Plugin                                                                                              |

<p class="schema-def"><a id="schema-moves"></a>Moves</p>

For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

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

<p class="schema-def"><a id="schema-kanban-plugin"></a>Kanban plugin</p>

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

<p class="schema-def"><a id="schema-environment"></a>Environment</p>

Set for its command; {port} is filled in.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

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

<p class="schema-def"><a id="schema-tools-2"></a>Tools</p>

| Property | Type                          | Default | Description                                                                                   |
| -------- | ----------------------------- | ------- | --------------------------------------------------------------------------------------------- |
| `agent`  | `string` or `array of string` |         | The agent that runs this tool when an instruction names none, over the tool's own preference. |

<p class="schema-def"><a id="schema-fields-2"></a>Fields</p>

| Property      | Type                                | Default  | Description |
| ------------- | ----------------------------------- | -------- | ----------- |
| `type`        | `"TEXT"` \| `"INTEGER"` \| `"REAL"` | `"TEXT"` |             |
| `description` | `string`                            |          |             |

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
  "$id": "tkt.schema.json",
  "title": "tkt config",
  "description": "A tracker's tkt.json, or a folder of plugins' one; a plugin's own tkt.json is #/$defs/plugin. The plugins/schema wiki page explains each key.",
  "$ref": "#/$defs/config",
  "$defs": {
    "config": {
      "title": "tkt config",
      "type": "object",
      "additionalProperties": false,
      "x-defaultProperties": [
        "agent",
        "classifier",
        "actions"
      ],
      "properties": {
        "agent": {
          "$ref": "#/$defs/agentChoice",
          "title": "Agent",
          "description": "The agent skill and prompt actions run by default: a name from agents, or a command holding {prompt}."
        },
        "classifier": {
          "$ref": "#/$defs/classifierChoice",
          "title": "Classifier",
          "description": "The classifier actions with verdicts run by default: a name from classifiers, or a command holding {prompt} and {schema}. Without one, they run the agent."
        },
        "actions": {
          "$ref": "#/$defs/actions"
        },
        "statuses": {
          "$ref": "#/$defs/statuses"
        },
        "subsystems": {
          "$ref": "#/$defs/statuses"
        },
        "types": {
          "$ref": "#/$defs/statuses"
        },
        "priorities": {
          "$ref": "#/$defs/statuses"
        },
        "severities": {
          "$ref": "#/$defs/statuses"
        },
        "resolutions": {
          "$ref": "#/$defs/statuses"
        },
        "services": {
          "$ref": "#/$defs/services"
        },
        "plugins": {
          "title": "Plugins",
          "description": "What each plugin adds, by plugin name.",
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z0-9_\\-]+$"
          },
          "properties": {
            "kanban": {
              "$ref": "#/$defs/plugin-kanban"
            },
            "ircd": {
              "$ref": "#/$defs/plugin-ircd"
            },
            "bots": {
              "$ref": "#/$defs/plugin-bots"
            },
            "ui": {
              "$ref": "#/$defs/plugin-ui"
            },
            "jsonrpc": {
              "$ref": "#/$defs/plugin-jsonrpc"
            },
            "harness": {
              "$ref": "#/$defs/plugin-harness"
            }
          },
          "additionalProperties": {
            "$ref": "#/$defs/plugin"
          }
        }
      }
    },
    "enabled": {
      "title": "Enabled",
      "description": "false drops this record after the layers merge, so a nearer file can remove an inherited one.",
      "type": "boolean",
      "default": true
    },
    "icon": {
      "title": "Icon",
      "description": "A tabler icon name, as tabler.io/icons shows them.",
      "type": "string",
      "pattern": "^[a-z0-9\\-]+$"
    },
    "argv": {
      "type": "array",
      "items": {
        "type": "string"
      },
      "minItems": 1
    },
    "agentName": {
      "type": "string",
      "pattern": "^[a-z0-9_\\-]+$"
    },
    "agentCommand": {
      "title": "Agent command",
      "description": "A coding agent run with {prompt}: a line of bash, or a list of arguments run without a shell. {schema}, when present, gets a JSON Schema of the action's verdicts; without it, the prompt asks for a VERDICT line instead.",
      "x-switcherInput": "select-inline",
      "anyOf": [
        {
          "title": "Agent command",
          "x-switcherTitle": "Bash",
          "type": "string",
          "pattern": "\\{prompt\\}",
          "x-format": "textarea"
        },
        {
          "title": "Agent command",
          "x-switcherTitle": "Arguments",
          "type": "array",
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "contains": {
            "type": "string",
            "pattern": "\\{prompt\\}"
          }
        }
      ]
    },
    "agents": {
      "title": "Agents",
      "description": "Agent commands by name, for agent and an action's agent to pick from; each gets a bot of its own in the bots plugin. Every enabled plugin's are gathered under the harness plugin's, whose own win.",
      "type": "object",
      "propertyNames": {
        "$ref": "#/$defs/agentName"
      },
      "additionalProperties": {
        "$ref": "#/$defs/agentCommand"
      }
    },
    "agentChoice": {
      "x-switcherInput": "select-inline",
      "anyOf": [
        {
          "title": "Agent",
          "x-switcherTitle": "Name",
          "$ref": "#/$defs/agentName"
        },
        {
          "title": "Agent",
          "x-switcherTitle": "Command",
          "$ref": "#/$defs/agentCommand"
        }
      ]
    },
    "classifierCommand": {
      "title": "Classifier command",
      "description": "A model run with {prompt} that answers only through {schema}, a JSON Schema of the action's verdicts: a line of bash, or a list of arguments run without a shell.",
      "x-switcherInput": "select-inline",
      "anyOf": [
        {
          "title": "Classifier command",
          "x-switcherTitle": "Bash",
          "type": "string",
          "allOf": [
            {
              "pattern": "\\{prompt\\}"
            },
            {
              "pattern": "\\{schema\\}"
            }
          ],
          "x-format": "textarea"
        },
        {
          "title": "Classifier command",
          "x-switcherTitle": "Arguments",
          "type": "array",
          "items": {
            "type": "string"
          },
          "minItems": 1,
          "allOf": [
            {
              "contains": {
                "type": "string",
                "pattern": "\\{prompt\\}"
              }
            },
            {
              "contains": {
                "type": "string",
                "pattern": "\\{schema\\}"
              }
            }
          ]
        }
      ]
    },
    "classifiers": {
      "title": "Classifiers",
      "description": "Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win.",
      "type": "object",
      "propertyNames": {
        "$ref": "#/$defs/agentName"
      },
      "additionalProperties": {
        "$ref": "#/$defs/classifierCommand"
      }
    },
    "tools": {
      "title": "Tools",
      "description": "Settings for harness tools, by tool name. Every enabled plugin's are gathered under the harness plugin's, whose own win.",
      "type": "object",
      "additionalProperties": {
        "type": "object",
        "properties": {
          "agent": {
            "$ref": "#/$defs/agentChoice",
            "title": "Agent",
            "description": "The agent that runs this tool when an instruction names none, over the tool's own preference."
          }
        }
      }
    },
    "classifierChoice": {
      "x-switcherInput": "select-inline",
      "anyOf": [
        {
          "title": "Classifier",
          "x-switcherTitle": "Name",
          "$ref": "#/$defs/agentName"
        },
        {
          "title": "Classifier",
          "x-switcherTitle": "Command",
          "$ref": "#/$defs/classifierCommand"
        }
      ]
    },
    "actions": {
      "title": "Actions",
      "description": "Buttons in the web ui that run commands on the server.",
      "type": "array",
      "items": {
        "$ref": "#/$defs/action"
      }
    },
    "action": {
      "title": "Action",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "name"
      ],
      "x-defaultProperties": [
        "name",
        "label",
        "icon"
      ],
      "x-switcherInput": "select-inline",
      "oneOf": [
        {
          "title": "Action",
          "x-switcherTitle": "Command",
          "required": [
            "command"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "skill"
                ]
              },
              {
                "required": [
                  "prompt"
                ]
              },
              {
                "required": [
                  "script"
                ]
              },
              {
                "required": [
                  "each"
                ]
              }
            ]
          },
          "default": {
            "name": "new-action",
            "label": "New action",
            "command": "true"
          }
        },
        {
          "title": "Action",
          "x-switcherTitle": "Skill",
          "required": [
            "skill"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "command"
                ]
              },
              {
                "required": [
                  "prompt"
                ]
              },
              {
                "required": [
                  "script"
                ]
              },
              {
                "required": [
                  "each"
                ]
              }
            ]
          }
        },
        {
          "title": "Action",
          "x-switcherTitle": "Prompt",
          "required": [
            "prompt"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "command"
                ]
              },
              {
                "required": [
                  "skill"
                ]
              },
              {
                "required": [
                  "script"
                ]
              },
              {
                "required": [
                  "each"
                ]
              }
            ]
          }
        },
        {
          "title": "Action",
          "x-switcherTitle": "Script",
          "required": [
            "script"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "command"
                ]
              },
              {
                "required": [
                  "skill"
                ]
              },
              {
                "required": [
                  "prompt"
                ]
              },
              {
                "required": [
                  "each"
                ]
              },
              {
                "required": [
                  "comment"
                ]
              }
            ]
          }
        },
        {
          "title": "Action",
          "x-switcherTitle": "Batch",
          "required": [
            "each"
          ],
          "not": {
            "anyOf": [
              {
                "required": [
                  "command"
                ]
              },
              {
                "required": [
                  "skill"
                ]
              },
              {
                "required": [
                  "prompt"
                ]
              },
              {
                "required": [
                  "script"
                ]
              }
            ]
          }
        },
        {
          "title": "Action",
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
                  "command"
                ]
              },
              {
                "required": [
                  "skill"
                ]
              },
              {
                "required": [
                  "prompt"
                ]
              },
              {
                "required": [
                  "script"
                ]
              },
              {
                "required": [
                  "each"
                ]
              }
            ]
          }
        }
      ],
      "properties": {
        "name": {
          "title": "Name",
          "description": "Lowercase letters, digits and dashes; part of the url.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "label": {
          "title": "Label",
          "description": "The button text; defaults to the name.",
          "type": "string"
        },
        "command": {
          "title": "Command",
          "description": "A line of bash, or a list of arguments run without a shell. {ticket}, {repo} and {tkt} are filled in; one using {ticket} makes a ticket action.",
          "x-switcherInput": "select-inline",
          "anyOf": [
            {
              "title": "Command",
              "x-switcherTitle": "Bash",
              "type": "string",
              "minLength": 1,
              "x-format": "textarea"
            },
            {
              "title": "Command",
              "x-switcherTitle": "Arguments",
              "$ref": "#/$defs/argv"
            }
          ]
        },
        "skill": {
          "$ref": "#/$defs/argv",
          "title": "Skill",
          "description": "Instead of a command: the words after /tkt {ticket}, run by the agent."
        },
        "prompt": {
          "title": "Prompt",
          "description": "Instead of a command: a prompt for the agent, given whole as its {prompt}. {ticket}, {repo}, {tkt} and a plugin's context are filled in.",
          "type": "string",
          "minLength": 1,
          "x-format": "textarea"
        },
        "script": {
          "title": "Script",
          "description": "Instead of a command: the body of an async javascript function run in the browser, needing the jsonrpc plugin. It is given tkt (the tkt methods, such as tkt.set({id, status})), rpc (window.tktRpc), ticket (the ticket id or an empty string) and ctx (a plugin's context, such as ctx.board). A string it returns is shown as a toast.",
          "type": "string",
          "minLength": 1,
          "x-format": "textarea"
        },
        "scope": {
          "title": "Scope",
          "description": "For an action with no urn: project shows it on the actions page; plugin is shown by the plugin that defines it, which passes its own context, such as {board}.",
          "type": "string",
          "enum": [
            "project",
            "plugin"
          ],
          "default": "project"
        },
        "urn": {
          "title": "Attach to",
          "description": "The tickets, wiki pages or tree paths it shows and runs on, as a urn pattern; an action with one takes no scope. * matches within one segment, a / included, and stops at a colon, a # or a semicolon.",
          "type": "string",
          "pattern": "^urn:tkt:(ticket:|wiki:|src:git::|src:fs::).+",
          "examples": [
            "urn:tkt:ticket:*",
            "urn:tkt:wiki:templates/*",
            "urn:tkt:src:git::plugins/*",
            "urn:tkt:src:fs::*.py"
          ]
        },
        "group": {
          "title": "Group",
          "description": "A submenu dropdown to put the action in, as Tools.",
          "type": "string"
        },
        "shy": {
          "title": "Shy",
          "description": "Its button stays hidden until the period key shows shy elements.",
          "type": "boolean"
        },
        "listed": {
          "title": "Listed",
          "description": "False leaves it out of the submenu; it still runs from a page tool that fronts it, as planner's guess_empties fronts guess-empties.",
          "type": "boolean",
          "default": true
        },
        "hint": {
          "title": "Hint",
          "description": "Its submenu entry's tooltip, in place of the job, label and page.",
          "type": "string"
        },
        "tags": {
          "title": "Tags",
          "description": "Words its submenu entry carries in data-tags, for css to style it by.",
          "type": "array",
          "items": {
            "type": "string",
            "pattern": "^[\\w\\-]+$"
          }
        },
        "comment": {
          "title": "Comment",
          "description": "Post the exit code and the end of the log to the ticket the run started from.",
          "type": "boolean",
          "default": false
        },
        "agent": {
          "$ref": "#/$defs/agentName",
          "title": "Agent",
          "description": "For a skill or prompt: the agent to run it, by name from agents, instead of the default."
        },
        "classifier": {
          "$ref": "#/$defs/agentName",
          "title": "Classifier",
          "description": "For a skill or prompt with verdicts: the classifier to run it, by name from classifiers, instead of the default."
        },
        "input": {
          "title": "Input",
          "description": "For a skill or prompt: a line of bash whose output the agent reads on stdin, such as tkt show {ticket}.",
          "type": "string",
          "minLength": 1
        },
        "verdicts": {
          "title": "Verdicts",
          "description": "For a skill or prompt: the words it may answer with. It runs with the classifier when one resolves, else the agent; the answer is held to them, and the run reports which one it gave.",
          "type": "array",
          "items": {
            "type": "string",
            "pattern": "^\\S+$"
          },
          "minItems": 1,
          "uniqueItems": true
        },
        "rpc": {
          "title": "RPC",
          "description": "Instead of a command: a plugin's json-rpc method, as plugin.method, called with the context as its params. What it writes to stderr is the job's log; its reply is the job's result.",
          "type": "string",
          "pattern": "^[a-z0-9][a-z0-9_-]*\\.[A-Za-z_][\\w.]*$"
        },
        "params": {
          "title": "Params",
          "description": "An rpc action's own params, which its ticket's id, as ticket, and then its context go over.",
          "type": "object"
        },
        "timeout": {
          "title": "Timeout",
          "description": "Seconds a job may run before it is ended, with everything it started.",
          "type": "integer",
          "minimum": 1
        },
        "each": {
          "title": "Each",
          "description": "Instead of a command: a ticket action, by name, to run for each of the tickets given as context tickets. The batch is a project or plugin action.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "parallel": {
          "title": "Parallel",
          "description": "For a batch: how many tickets run at a time.",
          "type": "integer",
          "minimum": 1,
          "maximum": 8,
          "default": 1
        },
        "lane": {
          "title": "Lane",
          "description": "For a batch shown by kanban: the lane whose tickets it takes. The button shows only on boards with that lane.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "moves": {
          "title": "Moves",
          "description": "For a batch shown by kanban: a verdict word to the lane the board moves those tickets to when the batch ends.",
          "type": "object",
          "additionalProperties": {
            "type": "string",
            "pattern": "^[a-z0-9\\-]+$"
          }
        },
        "icon": {
          "$ref": "#/$defs/icon"
        },
        "enabled": {
          "$ref": "#/$defs/enabled"
        }
      }
    },
    "shortcut": {
      "title": "Shortcut",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "key"
      ],
      "oneOf": [
        {
          "required": [
            "url"
          ]
        },
        {
          "required": [
            "call"
          ]
        },
        {
          "required": [
            "group"
          ]
        }
      ],
      "x-defaultProperties": [
        "key",
        "url",
        "label"
      ],
      "properties": {
        "key": {
          "title": "Key",
          "description": "The key as the browser names it, such as k, ? or /.",
          "type": "string",
          "minLength": 1
        },
        "url": {
          "title": "URL",
          "description": "Clicks the page's link whose path, and query when given, ends with this; the key does nothing on a page without one.",
          "type": "string",
          "minLength": 1
        },
        "call": {
          "title": "Call",
          "description": "A function to run: a bare name is a tkt.ui function, a dotted one a path under tkt, such as session.open.",
          "type": "string",
          "minLength": 1
        },
        "group": {
          "title": "Group",
          "description": "A main menu group to open, by its key, with the focus on its first entry; a group of one entry has its link focused.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "label": {
          "title": "Label",
          "description": "A word or two for the footer and the toast; the link's label, or else the url or call, when left out.",
          "type": "string"
        },
        "hint": {
          "title": "Hint",
          "description": "A line under the label in the key reference.",
          "type": "string"
        }
      }
    },
    "menuEntry": {
      "title": "Menu entry",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "label"
      ],
      "x-defaultProperties": [
        "label",
        "icon",
        "tooltip",
        "url",
        "group"
      ],
      "properties": {
        "label": {
          "title": "Label",
          "description": "The entry's name; shown as text when there is no icon.",
          "type": "string"
        },
        "icon": {
          "$ref": "#/$defs/icon"
        },
        "tooltip": {
          "title": "Tooltip",
          "description": "The hover text; defaults to the label.",
          "type": "string"
        },
        "url": {
          "title": "Url",
          "description": "Where it goes; defaults to the plugin's own page. One starting with / is under the tracker's root.",
          "type": "string"
        },
        "cap": {
          "title": "Capabilities",
          "description": "Fossil capability letters; any one of them shows the entry.",
          "type": "string",
          "pattern": "^[a-zA-Z0-9]*$"
        },
        "group": {
          "title": "Group",
          "description": "Entries sharing a group, from any plugin, go under one dropdown button once there are two of them; new is the built-in group of New Ticket.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "section": {
          "title": "Section",
          "description": "Instead of a section of the plugin's own: one of tkt's, which the entry leads.",
          "type": "string",
          "enum": [
            "tickets",
            "view",
            "site"
          ]
        },
        "before": {
          "title": "Before",
          "description": "Instead of a section of the plugin's own: just before one of tkt's or fossil's own entries, named by the start of its label.",
          "type": "string",
          "examples": [
            "Fossil Site Map",
            "Login"
          ]
        },
        "shy": {
          "title": "Shy",
          "description": "Hidden until the period key shows shy elements, for lab and debugging entries; a dropdown of shy entries alone is shy too.",
          "type": "boolean"
        },
        "enabled": {
          "$ref": "#/$defs/enabled"
        }
      }
    },
    "path": {
      "type": "string",
      "pattern": "^[A-Za-z0-9_][A-Za-z0-9_.\\/\\-]*$",
      "not": {
        "pattern": "\\.\\."
      }
    },
    "skinEntry": {
      "title": "Skin",
      "description": "Files added to fossil's built-in pages. A plugin's own pages link their files themselves.",
      "type": "object",
      "additionalProperties": false,
      "required": [
        "pages"
      ],
      "properties": {
        "pages": {
          "title": "Pages",
          "description": "Fossil page names, such as chat, or * for every page. Never ext, where plugins' own pages live.",
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "string",
            "anyOf": [
              {
                "title": "Page",
                "pattern": "^[a-z0-9_\\-]+$",
                "not": {
                  "const": "ext"
                }
              },
              {
                "title": "Every page",
                "const": "*"
              }
            ]
          }
        },
        "css": {
          "title": "Stylesheets",
          "description": "Paths under the plugin's web folder.",
          "type": "array",
          "items": {
            "$ref": "#/$defs/path"
          }
        },
        "js": {
          "title": "Scripts",
          "description": "Paths under the plugin's web folder, loaded deferred.",
          "type": "array",
          "items": {
            "$ref": "#/$defs/path"
          }
        },
        "enabled": {
          "$ref": "#/$defs/enabled"
        }
      }
    },
    "statuses": {
      "title": "Choices",
      "description": "Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form.",
      "type": "array",
      "uniqueItems": true,
      "items": {
        "type": "string",
        "pattern": "^[A-Za-z][A-Za-z0-9_]*$"
      }
    },
    "fields": {
      "title": "Fields",
      "description": "Columns this plugin adds to the ticket table, by name; tkt init writes them into fossil's ticket schema. A name tkt's own table has is ignored.",
      "type": "object",
      "propertyNames": {
        "pattern": "^[a-z][a-z0-9_]*$"
      },
      "additionalProperties": {
        "type": "object",
        "additionalProperties": false,
        "properties": {
          "type": {
            "enum": [
              "TEXT",
              "INTEGER",
              "REAL"
            ],
            "default": "TEXT"
          },
          "description": {
            "type": "string"
          }
        }
      }
    },
    "requires": {
      "title": "Requires",
      "description": "What an enabled plugin needs from the host, checked by its command, tkt init and tkt start.",
      "type": "object",
      "additionalProperties": true,
      "properties": {
        "strict": {
          "title": "Strict",
          "description": "Fail when a requirement is unmet, rather than warn.",
          "type": "boolean",
          "default": false
        },
        "plugins": {
          "title": "Plugins",
          "description": "Other plugins that must be active.",
          "type": "array",
          "items": {
            "type": "string",
            "minLength": 1
          }
        },
        "tools": {
          "title": "Tools",
          "description": "Commands that must be on PATH.",
          "type": "array",
          "items": {
            "type": "string",
            "minLength": 1
          }
        },
        "assert": {
          "title": "Asserts",
          "description": "Shell commands that must succeed, run from the tracker's folder.",
          "type": "array",
          "items": {
            "type": "string",
            "minLength": 1
          }
        }
      }
    },
    "plugin": {
      "title": "Plugin",
      "type": "object",
      "additionalProperties": true,
      "x-defaultProperties": [
        "enabled",
        "menu",
        "actions",
        "skin"
      ],
      "properties": {
        "description": {
          "title": "Description",
          "description": "What the plugin is for, in markdown; its page in plugman shows it.",
          "type": "string",
          "format": "textarea"
        },
        "init": {
          "title": "Init",
          "description": "What tkt init runs of the plugin's command: init on every init, demo as init --demo on init --demo, build as init --build. A plugin that lists none is not run.",
          "type": "array",
          "items": {
            "enum": [
              "init",
              "demo",
              "build"
            ]
          },
          "uniqueItems": true
        },
        "main": {
          "title": "Main view",
          "description": "The url of the plugin's main view, which its docs link to; defaults to its own page when a menu entry has no url, else its first menu url.",
          "type": "string"
        },
        "route": {
          "title": "Route",
          "description": "The short path the plugin's pages are served at from the site's root, as /w for wiki; defaults to /<name>. It must not be one of fossil's own pages or one of the hub's paths.",
          "type": "string",
          "pattern": "^/[a-z][a-z0-9-]*$"
        },
        "enabled": {
          "title": "Enabled",
          "description": "Whether the plugin is in use on this tracker.",
          "type": "boolean",
          "default": true
        },
        "core": {
          "title": "Core",
          "description": "A core plugin cannot be disabled; enabled false is ignored.",
          "type": "boolean",
          "default": false
        },
        "requires": {
          "$ref": "#/$defs/requires"
        },
        "cli_name": {
          "title": "Command name",
          "description": "The word after tkt that runs this plugin's command; defaults to the plugin's folder name.",
          "type": "string",
          "pattern": "^[a-z0-9\\-]+$"
        },
        "kind": {
          "title": "Kind",
          "description": "The kind its urns name, as in urn:tkt:<kind>:<id>; defaults to the plugin's folder name.",
          "type": "string",
          "pattern": "^[a-z][a-z0-9\\-]*$"
        },
        "urn_browser": {
          "title": "In the urn browser",
          "description": "Whether its kind is a branch of the urn browser.",
          "type": "boolean",
          "default": false
        },
        "menu": {
          "title": "Menu",
          "type": "array",
          "items": {
            "$ref": "#/$defs/menuEntry"
          }
        },
        "shortcut": {
          "title": "Shortcuts",
          "description": "Keys this plugin owns on every page; tkt init gathers them from all plugins, the first to claim a key winning.",
          "type": "array",
          "items": {
            "$ref": "#/$defs/shortcut"
          }
        },
        "sections": {
          "title": "Section buttons",
          "description": "Buttons on each section of a ticket or wiki page: each runs its bot on that section and places the reply there, through session.bot_note.",
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "name",
              "bot"
            ],
            "properties": {
              "name": {
                "type": "string",
                "pattern": "^[a-z0-9-]+$"
              },
              "label": {
                "type": "string"
              },
              "icon": {
                "$ref": "#/$defs/icon"
              },
              "bot": {
                "type": "string"
              },
              "kinds": {
                "type": "array",
                "items": {
                  "enum": [
                    "ticket",
                    "wiki"
                  ]
                }
              }
            }
          }
        },
        "routes": {
          "title": "Routes",
          "description": "Views this plugin's pages give urns of any kind, by kind then view name: a page address with {id} for the urn's id, encoded whole, or {path} for it as a path. A kind's own routes win. src: {symbolist: /ext/tkt/plugin/planner/symbolist?at={id}} routes urn:tkt:src:git::a.py#L3;view=symbolist.",
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z][a-z0-9-]*$"
          },
          "additionalProperties": {
            "type": "object",
            "propertyNames": {
              "pattern": "^[a-z][a-z0-9-]*$"
            },
            "additionalProperties": {
              "type": "string",
              "pattern": "^/"
            }
          }
        },
        "menu_groups": {
          "title": "Menu groups",
          "description": "Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins.",
          "type": "object",
          "propertyNames": {
            "pattern": "^[a-z0-9-]+$"
          },
          "additionalProperties": {
            "title": "Menu group",
            "type": "object",
            "additionalProperties": false,
            "properties": {
              "label": {
                "title": "Label",
                "description": "Defaults to the key, capitalized.",
                "type": "string"
              },
              "icon": {
                "$ref": "#/$defs/icon"
              },
              "members": {
                "title": "Members",
                "description": "Fossil's own menu entries this group takes in, by label.",
                "type": "array",
                "items": {
                  "type": "string"
                }
              }
            }
          }
        },
        "actions": {
          "$ref": "#/$defs/actions"
        },
        "agents": {
          "$ref": "#/$defs/agents"
        },
        "agent": {
          "$ref": "#/$defs/agentChoice",
          "title": "Agent",
          "description": "This plugin's default agent for its skill and prompt actions, over the project's."
        },
        "classifiers": {
          "$ref": "#/$defs/classifiers"
        },
        "tools": {
          "$ref": "#/$defs/tools"
        },
        "classifier": {
          "$ref": "#/$defs/classifierChoice",
          "title": "Classifier",
          "description": "This plugin's default classifier for its actions with verdicts, over the project's."
        },
        "skin": {
          "title": "Skin",
          "description": "Stylesheets and scripts for fossil's built-in pages.",
          "type": "array",
          "items": {
            "$ref": "#/$defs/skinEntry"
          }
        },
        "fields": {
          "$ref": "#/$defs/fields"
        },
        "statuses": {
          "$ref": "#/$defs/statuses"
        },
        "subsystems": {
          "$ref": "#/$defs/statuses"
        },
        "types": {
          "$ref": "#/$defs/statuses"
        },
        "priorities": {
          "$ref": "#/$defs/statuses"
        },
        "severities": {
          "$ref": "#/$defs/statuses"
        },
        "resolutions": {
          "$ref": "#/$defs/statuses"
        },
        "services": {
          "$ref": "#/$defs/services"
        },
        "websocket": {
          "title": "Websocket",
          "description": "What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG.",
          "type": "object",
          "properties": {
            "description": {
              "title": "Description",
              "type": "string"
            },
            "args": {
              "title": "Example args",
              "description": "Args the hub's demo opens the socket with, one card each; an empty one opens it with none.",
              "type": "array",
              "items": {
                "type": "string"
              }
            }
          }
        },
        "mcp": {
          "title": "MCP",
          "description": "What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled.",
          "type": "object",
          "properties": {
            "prompts": {
              "title": "Prompts",
              "description": "Prompts the gateway serves as <plugin>.<name>, each an @ reference: a file, its {plugin_dir} filled in and a relative path taken from the plugin's folder, or a src urn such as @github:owner/repo[@hash]:path for a public file, cached by tkt init and read from the cache after that. Without a hash the default branch is read.",
              "type": "object",
              "propertyNames": {
                "pattern": "^[A-Za-z0-9_-]+$"
              },
              "additionalProperties": {
                "type": "string",
                "pattern": "^@"
              }
            }
          }
        }
      }
    },
    "services": {
      "title": "Services",
      "description": "Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.",
      "type": "object",
      "propertyNames": {
        "pattern": "^[a-z0-9_\\-]+$"
      },
      "additionalProperties": {
        "$ref": "#/$defs/service"
      }
    },
    "service": {
      "title": "Service",
      "type": "object",
      "additionalProperties": true,
      "x-defaultProperties": [
        "label",
        "type",
        "port",
        "cmd"
      ],
      "properties": {
        "label": {
          "title": "Label",
          "type": "string"
        },
        "description": {
          "title": "Description",
          "description": "Markdown.",
          "type": "string",
          "x-format": "textarea"
        },
        "enabled": {
          "$ref": "#/$defs/enabled"
        },
        "type": {
          "title": "Type",
          "description": "managed: tkt starts and stops it with its cmd. monitored: tkt only checks it. Defaults to managed when cmd is set.",
          "enum": [
            "managed",
            "monitored"
          ]
        },
        "port": {
          "title": "Port",
          "description": "A port, or {port}+N for an offset from tkt's own port.",
          "oneOf": [
            {
              "type": "integer",
              "minimum": 1,
              "maximum": 65535
            },
            {
              "type": "string",
              "pattern": "^\\{port\\}\\+[0-9]+$"
            }
          ]
        },
        "cmd": {
          "$ref": "#/$defs/argv",
          "title": "Command",
          "description": "The command a managed service runs."
        },
        "env": {
          "title": "Environment",
          "description": "Set for its command; {port} is filled in.",
          "type": "object",
          "additionalProperties": {
            "type": "string"
          }
        },
        "health": {
          "title": "Health path",
          "description": "An http path on its port that answers while it is up.",
          "type": "string"
        }
      }
    },
    "plugin-kanban": {
      "$ref": "../kanban/tkt.schema.json"
    },
    "plugin-ircd": {
      "$ref": "../ircd/tkt.schema.json"
    },
    "plugin-bots": {
      "$ref": "../bots/tkt.schema.json"
    },
    "plugin-ui": {
      "$ref": "../ui/tkt.schema.json"
    },
    "plugin-jsonrpc": {
      "$ref": "../jsonrpc/tkt.schema.json"
    },
    "plugin-harness": {
      "$ref": "../harness/tkt.schema.json"
    },
    "plugin-hub": {
      "$ref": "../hub/tkt.schema.json"
    }
  }
}
```

</details>
</details>

## Docs pages

`tkt init` keeps plugman's wiki pages current, such as `plugins/schema`, which documents the config format.

<a id="references"></a>

## References

[^schema]: [plugins/plugman/tkt.schema.json](https://github.com/mattvonrocketstein/tkt/blob/main/plugins/plugman/tkt.schema.json)
