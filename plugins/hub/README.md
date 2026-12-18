<!-- generated from docs/plugins/hub.md.j2 by make docs; edit that file instead -->

# hub

websocketd in a container, carrying each plugin's `websocket.js` as a named socket over one websocket per page. The [static](../static/README.md) plugin and the [ui](../ui/README.md) plugin's log streams use it.

Not to be confused with [jsonrpc](../jsonrpc/README.md), which answers one POST per call through fossil's CGI. The hub also serves [git](../git/README.md) under `/git/`.

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: The ingress and what it routes to
---
flowchart LR
  page["page"] -- "http, ws :3333" --> ingress
  agent["agents (host)"] -- "http :3333/mcp" --> ingress
  ingress -- "/, pages; :3333+9016" --> fossil["fossil (host)"]
  subgraph net["docker network tkt-&lt;id&gt;"]
    ingress["ingress (nginx)"] -- "/_hub/mux" --> hub["hub: websocketd, hub.js"]
    ingress -- "/_hub/irc" --> ircd["ircd.irc.tkt"]
    ingress -- "/git/" --> git["git.git.tkt"]
    ingress -- "/mcp" --> gateway["gateway.mcp.tkt"]
    hub -- "ircd socket" --> ircd
    hub -- "mcp socket" --> gateway
  end
```

## CLI

- `tkt hub up`

  The hub in the foreground; the hub service runs this

- `tkt hub down`

  Stop and remove the hub's container

- `tkt hub ps [--json]`

  The hub's containers; --json as json

- `tkt hub stat [--json]`

  The hub's service, containers and sockets; --json as json

- `tkt hub sockets`

  The sockets the hub would serve, as json

- `tkt hub version`

  The running hub's websocketd and nginx versions, as json

- `tkt hub urn`

  The urn runner in the foreground, on the host; the urn service runs this

- `tkt hub pages`

  Plugin pages from one process, in the foreground; the pages service runs this

The `hub` service runs `tkt hub up`, so it starts and stops with the rest:

```bash
tkt services start hub
```

`up` needs docker. Each tracker gets its own compose project, from [docker-compose.yml](docker-compose.yml).

## Web UI

**Hub** in the lab menu shows websocketd's config, the ingress's proxied paths with their state, and every socket the plugins contribute.

<a id="websocketd"></a>

### websocketd

[websocketd](http://websocketd.com/) runs in the `hub` container and starts `hub.js` once per page's websocket. The page reaches it at `/_hub/mux`, through the ingress on the hub's port. Its command and flags come from [docker-compose.yml](docker-compose.yml):

```bash
websocketd --port=8096 /bin/sh -c 'exec /opt/tkt/host/tkt --js "$HUB_DIR/hub.js"'
```

<a id="proxy"></a>

### Proxy

The `ingress` container, nginx, is the one published port for every docker service. Its paths and where each goes come from [docker-compose.yml](docker-compose.yml):

| Path        | Goes to                                                    |
| ----------- | ---------------------------------------------------------- |
| `/`         | the host's fossil, each html page with `ui.proxy.js` added |
| `/_hub/mux` | the hub's websocketd                                       |
| `/_hub/irc` | the ircd plugin's IRC websocket                            |
| `/git/`     | the git plugin's cgit                                      |
| `/mcp`      | the mcp plugin's gateway, through njs                      |

A page whose service is down gets a page that retries until it is up. The Proxy card shows each path's state, as does the json:

```bash
curl -s 'http://localhost:3333/hub?format=json' | jq .proxy
```

<a id="web-sockets"></a>

### Web sockets

Each socket is a plugin's `websocket.js`, from the [plugin contract](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-sockets), carried over the page's one websocket. `/demo` opens each with its example args.

A page opens a socket through the ui plugin; the object it gets back is shaped like a `WebSocket`:

```javascript
tkt.ui.hub().then(function (mux) {
  var s = mux.open('hub', 'clock');
  s.onmessage = function (e) { console.log(e.data); };
  s.send('500');
});
```

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:hub
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                  | Summary                                                                                                         |
| ------ | -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| GET    | `/hub/`: `urn:tkt:plugin:hub` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          | websocketd's config and the sockets the plugins contribute; its json is the same facts.                         |
| GET    | `/hub/state` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                           | Whether websocketd answers, and on which port: all a page needs before it opens the hub's websocket.            |
| GET    | `/hub/demo`: `urn:tkt:plugin:hub/demo` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | A card for each socket and example arg, all of them over the page's one websocket.                              |
| GET    | `/hub/find`                                                                                                                            | What a bare name or a urn at the site's root names, by its short route; a page saying so when it names nothing. |

<a id="prompts"></a>

## Prompts

Its [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts):

| Prompt  | File                                     |
| ------- | ---------------------------------------- |
| compact | [prompts/compact.md](prompts/compact.md) |
| elab    | [prompts/elab.md](prompts/elab.md)       |

<a id="roles"></a>

## Roles

This plugin does not contribute [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles).

<a id="tools"></a>

## Tools

| Tool        | Effect                                                                                                             |
| ----------- | ------------------------------------------------------------------------------------------------------------------ |
| `elaborate` | A section's body elaborated from itself and its field: longer, what it implies spelled out, no fact added or lost. |
| `compact`   | A section's body compressed without loss: shorter, every fact and reference kept, its form kept.                   |

<a id="actions"></a>

## Actions

This plugin does not contribute [actions](https://mattvonrocketstein.github.io/tkt/plugins/jobs/#domain-model).

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="base-container"></a>

## Base Container

| Image                      | Base                                                | Adds                                                  | Size  |
| -------------------------- | --------------------------------------------------- | ----------------------------------------------------- | ----- |
| `tkt-hub/websocketd:spike` | [alpine:3.21](https://hub.docker.com/_/alpine)      | [websocketd](https://github.com/joewalnes/websocketd) | 22 MB |
| `nginx:1.27-alpine`        | [nginx:1.27-alpine](https://hub.docker.com/_/nginx) |                                                       | 77 MB |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "websocketd in a container, carrying each plugin's `websocket.js` as a named socket over one websocket per page.",
  "init": [
    "build"
  ],
  "core": true,
  "menu_groups": {
    "hub": {
      "label": "Tray",
      "members": [
        "Search",
        "GitHub",
        "Docs"
      ],
      "ui_icon": {
        "name": "poly-16-cell-deep-zoom-rapid",
        "size": 21,
        "fit": 18,
        "glow": "bright hover",
        "shade": "pencil"
      },
      "last": true
    }
  },
  "menu": [
    {
      "label": "Hub",
      "icon": "hexagon-asterisk",
      "group": "hub"
    },
    {
      "label": "Hub",
      "icon": "hexagon-asterisk",
      "ui_icon": {
        "name": "poly-16-cell-deep-tumble-zoom-rapid",
        "size": 32,
        "fit": 18,
        "color": "var(--tkt-status-idle)",
        "glow": "bright",
        "shade": "shade"
      },
      "group": "core"
    }
  ],
  "websocket": {
    "description": "The hub's own socket: with echo it answers each line in upper case, with clock it sends the time and takes an interval in ms.",
    "args": [
      "echo",
      "clock"
    ]
  },
  "urn_actions": [
    {
      "name": "extract-elab",
      "label": "Extract and elaborate",
      "icon": "arrow-fork-triple",
      "urn": "urn:tkt:(ticket|wiki):*:*:/*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "extract",
          "urn": "{urn};tool=self:extract"
        },
        {
          "name": "elaborate",
          "urn": "{last_urn};tool=elaborate"
        }
      ]
    },
    {
      "name": "demote",
      "label": "Demote",
      "icon": "arrow-bar-down",
      "hint": "Move the section out of the text into a note; the section is removed",
      "urn": "urn:tkt:(ticket|wiki):*:*:/*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "lift",
          "urn": "{urn};tool=self:lift;n=-1"
        }
      ]
    },
    {
      "name": "promote",
      "label": "Promote",
      "icon": "arrow-bar-up",
      "hint": "Merge into the description: sections replace those of the same name, new ones are added at the end; the comment is removed",
      "urn": "urn:tkt:ticket:*:/*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "lift",
          "urn": "{urn};tool=self:lift;n=1"
        }
      ]
    },
    {
      "name": "promote/replace",
      "label": "Promote (replace)",
      "icon": "arrow-bar-up",
      "hint": "Replace the whole description with this comment; the old description is overwritten and the comment is removed",
      "confirm": true,
      "go": "Replace",
      "urn": "urn:tkt:ticket:*:/*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "lift",
          "urn": "{urn};tool=self:lift;n=1;replace=all"
        }
      ]
    },
    {
      "name": "extract",
      "label": "Extract",
      "icon": "arrow-fork",
      "hint": "Make the section a new one below this, and leave a link to it in its place",
      "confirm": true,
      "go": "Extract",
      "urn": "urn:tkt:(ticket|wiki):*:*:/*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "extract",
          "urn": "{urn};tool=self:extract"
        }
      ]
    },
    {
      "name": "move",
      "label": "Move",
      "icon": "arrow-merge-right",
      "hint": "Move the section into another ticket or page, or under a section of one; nothing is left in its place",
      "go": "Move",
      "urn": "urn:tkt:(ticket|wiki):*:*:/*",
      "tags": [
        "structure"
      ],
      "ui": {
        "ask": {
          "to": {
            "label": "Where to: a ticket or page urn, under a section of one with #section, right after a sibling with ;after= or ahead of one with ;before=; empty makes a new one below this, with no link left",
            "placeholder": "a new one below this"
          }
        }
      },
      "steps": [
        {
          "name": "move",
          "urn": "{urn};tool=self:move"
        }
      ]
    },
    {
      "name": "compact-neighborhood",
      "label": "Compact Neighborhood",
      "icon": "fold-neighborhood",
      "hint": "Merge the neighbors, at most 3 at a time, into the most recently updated of each group; the rest are closed as OBE",
      "confirm": true,
      "go": "Compact",
      "urn": "urn:tkt:(ticket|wiki):*",
      "tags": [
        "topology"
      ],
      "steps": [
        {
          "name": "compact_neighborhood",
          "urn": "{urn};tool=self:compact_neighborhood"
        }
      ]
    },
    {
      "name": "comment-extract",
      "label": "Replace description",
      "icon": "navigation-up",
      "hint": "Make the comment the ticket's description in place of what is there; the comment is removed",
      "confirm": true,
      "go": "Replace",
      "urn": "urn:tkt:ticket:*:/*",
      "by": [
        "bot:user_story"
      ],
      "steps": [
        {
          "name": "extract",
          "urn": "{urn};tool=self:extract"
        }
      ]
    }
  ],
  "services": {
    "hub": {
      "label": "Hub",
      "description": "websocketd in a container: one websocket per page, carrying each plugin's websocket.js as a named socket.",
      "enabled": true,
      "type": "managed",
      "cmd": [
        "tkt",
        "hub",
        "up"
      ]
    },
    "pages": {
      "label": "Pages",
      "description": "Plugin pages from one process that stays up, which fossil's own program hands each request to.",
      "enabled": true,
      "type": "managed",
      "port": "{port}+9019",
      "cmd": [
        "tkt",
        "hub",
        "pages"
      ]
    }
  }
}
```

A plugin contributes a socket with a `websocket.js` at its root. Its `websocket` entry describes it for the Sockets page, and is passed to the script:

```json
"websocket": {"description": "What the socket does", "args": ["echo", "clock"]}
```

The script runs under tkt's own JS, one process per open socket. Each line on stdin is a message from the page, and each line it says is one back:

```javascript
const { say, stdin } = await import(std.getenv('HUB_LIB'));
stdin((line) => say(line.toUpperCase()));
```

| Variable                 | Value                                         |
| ------------------------ | --------------------------------------------- |
| `TKT_SOCKET`             | the socket's name                             |
| `TKT_SOCKET_ARG`         | the arg the page opened it with               |
| `TKT_SOCKET_CONFIG`      | the plugin's `websocket` entry, as json       |
| `TKT_SOCKET_DIR`         | the script's folder                           |
| `TKT_PROJECT`, `TKT_DIR` | the project and its `.tkt`, mounted read-only |

The hub's own [websocket.js](websocket.js) is the example: `echo` and `clock`.

</details>

<a id="schema"></a>

## Schema

The plugin's config schema[^schema]:

<details><summary>Schema reference</summary>

<div class="schema-ref" markdown="1">

<p class="schema-def"><a id="schema-hub"></a>Hub plugin</p>

The hub plugin's part of tkt config: plugins.hub, over the plugin schema all plugins share.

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

| Property   | Type                     | Default | Description                                                      |
| ---------- | ------------------------ | ------- | ---------------------------------------------------------------- |
| `hub`      | [Hub](#schema-hub-2)     |         | websocketd in a container; tkt hub up runs it on tkt's own port. |
| *any name* | [Service](#schema-hub-2) |         | Service                                                          |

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

<p class="schema-def"><a id="schema-hub-2"></a>Hub</p>

websocketd in a container; tkt hub up runs it on tkt's own port.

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

<p class="schema-def"><a id="schema-environment"></a>Environment</p>

Set for its command; {port} is filled in.

| Property   | Type     | Default | Description |
| ---------- | -------- | ------- | ----------- |
| *any name* | `string` |         |             |

</div>

<details><summary>tkt.schema.json</summary>

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Hub plugin",
  "description": "The hub plugin's part of tkt config: plugins.hub, over the plugin schema all plugins share.",
  "$ref": "../plugman/tkt.schema.json#/$defs/plugin",
  "x-defaultProperties": [
    "menu",
    "websocket",
    "services"
  ],
  "properties": {
    "services": {
      "title": "Services",
      "type": "object",
      "properties": {
        "hub": {
          "$ref": "../plugman/tkt.schema.json#/$defs/service",
          "title": "Hub",
          "description": "websocketd in a container; tkt hub up runs it on tkt's own port."
        }
      }
    }
  }
}
```

</details>
</details>

<a id="references"></a>

## References

[^schema]: [plugins/hub/tkt.schema.json](https://github.com/mattvonrocketstein/tkt/blob/main/plugins/hub/tkt.schema.json)
