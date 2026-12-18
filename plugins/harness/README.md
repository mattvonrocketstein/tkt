<!-- generated from docs/plugins/harness.md.j2 by make docs; edit that file instead -->

# harness

Central abstractions and ontology for AI are held by the `harness` plugin. Responsibilities include the ABCs and config schema for

> **models, agents, classifiers, capabilities, prompts, tools, roles, and [bots](../bots/README.md)**

Sounds complicated!, but lots of this is pure config over a schema. Besides config there's convention: `harness` is an open registration layer, where other plugins may contribute, and since [plugins can be defined per project](https://mattvonrocketstein.github.io/tkt/config/#plugin-folders), effectively projects can contribute. That might mean defining the things above that they wish to use directly, or overidding other config piecewise, or just referencing parts of the registry by name or [by urn](https://mattvonrocketstein.github.io/tkt/api/#urns).

Contribution is mostly *by layout,* e.g. a plugin with a prompts/ or roles/ folder or a tools.py or tools.js would like the layout parsed and *made available*, i.e. made to be organized, addressable, executable, and hungry for fresh context. Some of that stuff might involve [plugins/mcp](../mcp/README.md). In short though, besides config and config-merge, `harness` provides for **autodiscovery and tiered init.**.

See the default config for harness in [tkt.json](tkt.json), or consider the snippet:

```json
{
  "agent": "opus",
  "classifier": "haiku",
  "plugins": {
    "harness": {
      "agents": {
        "opus": "claude -p {prompt} --model opus",
        "qwen3": {"backend": "ollama", "model": "qwen3:latest"}
      },
      "classifiers": {
        "haiku": "claude -p {prompt} --model haiku --output-format json --json-schema {schema}"
      }
    }
  }
}
```

aql's model can also be a provider name instead of a classifier:

```json
{"classifier": "anthropic:claude-haiku-5-5"}
```

It goes to aql's pydantic-ai as a [model name](https://ai.pydantic.dev/models/overview/). Only the [anthropic](https://ai.pydantic.dev/models/anthropic/) provider is installed, and it reads `ANTHROPIC_API_KEY` from the caller's environment.

Used by [bots](../bots/README.md), [session](../session/README.md), [jobs](../jobs/README.md), aql and [inference](../inference/README.md).

<a id="domain-model"></a>

## Domain model

The detail behind the plugin contract's [tools, roles and prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-tools).

```mermaid
---
title: Domain model
---
flowchart TB
  role["Role"] -- is a --> prompt["Prompt"]
  tool["Tool"] -- framed by --> prompt
  tool -- runs on --> agent["Agent"]
  agent -- runs --> model["Model"]
  agent -- runs by --> template["Template"]
  tool -- needs --> grant["Grant"]
  agent -- may be given --> grant
  template -- writes --> grant
  classifier["Classifier"] -- is a --> agent
  acl["Command<br/>acl: agent command language"] -- binds to --> ail["Instruction<br/>ail: agent instruction language"]
  ail -- runs on --> agent
  ail -- may name --> tool
  tool -- asks by --> aql["Query<br/>aql: agent query language"]
  aql -- asks --> classifier
```

A run, by the same names: a tool's instruction goes over the gateway, then the tool queries an agent through aql; a task, and an instruction with no tool, run the agent directly.

```mermaid
---
title: One instruction, three ways to run
---
flowchart LR
  ail["AIL"] -->|no tool| resolve["Pieces"] --> agentrun["Agent.run"] --> reply["Reply: text"]
  ail -->|tool| call["gateway tools/call"] --> which{"Tool or Task"}
  which -->|Tool| aql["AQL.about"] --> uvx["uvx aql: model = agent or classifier"] --> data["Tool.Reply: data"]
  which -->|Task| again["AIL.run, framed by its prompt"] --> agentrun
```

| #   | Noun        | Is                                                                     | Notes                                                                                                |
| --- | ----------- | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| N1  | Agent       | an `Agent` from `agents`                                               | cli runs a process; any other backend names an engine                                                |
| N2  | Classifier  | an `Agent` from `classifiers`                                          | aql looks in classifiers, then agents                                                                |
| N3  | Model       | a `Model` urn                                                          | claude's aliases, or an engine's model; mchat's address                                              |
| N4  | Grant       | a name in `needs`, defined under `grants` by the plugin it starts with | an agent's `grants` list the ones it may be given; its template's plugin writes them for its command |
| N5  | Prompt      | an MCP prompt                                                          | from a plugin's `prompts/` or `roles/`                                                               |
| N6  | Role        | a prompt by location                                                   | it has a bot only when a tool is framed by it                                                        |
| N7  | Tool        | `harness.Tool.declare`                                                 | reply held to its aql's schema                                                                       |
| N8  | Template    | a command under `templates`                                            | a cli agent's command; its plugin writes the grants                                                  |
| N9  | Command     | an acl `Command`                                                       | one line said to a bot                                                                               |
| N10 | Instruction | an `AIL`                                                               | refs by urn, resolved to `Pieces`                                                                    |
| N11 | Query       | an `AQL`                                                               | answer held to a json schema                                                                         |

The agent a tool runs on is the first of: the instruction's `:<agent>`, `plugins.harness.tools.<name>.agent`, the tool's own `agent`, the agent of the tool bot's own name, the top-level `agent`.

"Tool" names four things: a harness `Tool` (N7), the MCP tool it is published as, a `ToolUrn`, which may also lead to a plugin's own tool, a `self` action or page code, and a cli agent's `tools`, the words its template allows.

<a id="languages"></a>

## acl, ail and aql

<a id="acl"></a>

### acl: the agent command language

A command is one line said to a bot. Parsing it needs no config: the words alone say who it's for, which urns it names and what it asks. See [acl.py](acl.py).

| Field     | Meaning                                            |
| --------- | -------------------------------------------------- |
| `bot`     | the bot it's said to, from `@<bot>`                |
| `agent`   | the agent a tool bot runs on, from `:<agent>`      |
| `refs`    | the urns it names, each listed once                |
| `request` | the rest of the words, each ref written as its urn |

```text
line  :=[ "@" bot ] [ ":" agent ] word*
word  := "!" urn [ "?" query ]    # a ref
       | urn [ "?" query ]        # a bare urn: is a ref too
       | text                     # the request
```

Parsed:

```text
@opus draw it                                  → bot=opus, request="draw it"
@diagram :opus draw it                         → bot=diagram, agent=opus
draw !ticket:abc123, please                    → refs=[urn:tkt:ticket:abc123], request="draw urn:tkt:ticket:abc123 please"
go !urn:tkt:mcp:prompts:roles/planner?topic=cache now
                                               → refs=[Ref(urn:tkt:mcp:prompts:roles/planner, {topic: cache})]
@diagram draw urn:tkt:wiki:SystemDiagrams.     → a bare urn is a ref too
do it !now !ticket://abc                       → no urns, so both stay words
```

`Command.bind` looks the bot and agent up in the config and gives an [instruction](#ail), or raises `Command.Exception` with a line fit to show the user. When the instruction resolves, a prompt's ref leaves the request, since the prompt instructs.

<a id="ail"></a>

### ail: the agent instruction language

An instruction says what to do by reference: which agent, which urns, what request. It holds no text of its own beyond the request. Resolving it fetches everything by value, and running it hands that to the agent. See [ail.py](ail.py).

| Field     | Meaning                                                               |
| --------- | --------------------------------------------------------------------- |
| `agent`   | the agent it runs on; `defaulted` when the config's default filled it |
| `request` | the instruction's words, each ref written as its urn                  |
| `library` | `Ref`s by urn; prompts instruct, the rest are read as resources       |
| `source`  | the `PrimarySource` it is about, such as a ticket                     |
| `history` | the conversation so far                                               |
| `frame`   | a frame for the run, such as a bot's                                  |
| `tool`    | an `urn:tkt:mcp:tools:` urn; when set, that tool runs it              |
| `needs`   | grants the agent must be given, such as `harness/web`                 |

Most come from a bound command. An agent's bot runs its agent; a tool's bot runs its tool on the agent named, else the default:

```python
Command(bot="opus", request="hi").bind(bots, history=("<a> yo",), frame="F")
# == AIL(agent="opus", request="hi", history=["<a> yo"], frame="F")

Command(bot="diagrammer", agent="qwen", refs=refs, request="draw").bind(bots, frame="F")
# == AIL(agent="qwen", request="draw", library=refs, tool=DIAGRAMMER)
```

Code builds one directly, as [edit.py](edit.py) and the planner's microscope do:

```python
tool.run(AIL(request=self.request, agent=config("agent") or ""))

AIL(agent=agent, request=_REQUEST % json.dumps(old, indent=2), source=PrimarySource(kind="ticket", id=full))
```

`AIL.resolve` gives `Pieces`: the prompt, the resources, the conversation and notes on anything the agent does not get. `AIL.run` resolves, hands the pieces to the agent and returns a `Reply`; an agent given MCP items runs through [uvx/ail.py](uvx/ail.py). The agent sees:

```text
<metadata key: value lines, notes>

<prompt label>:
<prompt text>

The conversation so far, oldest first:
<a> yo

<resource label>:
<resource text>

Request: draw urn:tkt:ticket:abc123 please

<source label>:
<source text>
```

<a id="aql"></a>

### aql: the agent query language

A query asks for data, not text: the answer must fit a json schema. Where an instruction gets a reply, a query gets fields. See [aql.py](aql.py).

| Field     | Meaning                                                   |
| --------- | --------------------------------------------------------- |
| `schema`  | the json schema the answer must fit                       |
| `prompt`  | what frames the question                                  |
| `input`   | what the model reads, such as a ticket                    |
| `fields`  | the schema's fields to resolve now; the rest stay pending |
| `known`   | fields already resolved, given as fact                    |
| `model`   | a classifier, an agent, or a provider name                |
| `retries` | how many more tries an answer that doesn't fit gets       |
| `needs`   | grants the model must be given                            |

A tool makes one from an instruction, as [tool.py](tool.py) does:

```python
query.about(framed, timeout).run()
```

`AQL.run` sends the query to [uvx/aql.py](uvx/aql.py), which asks the model, checks the answer and retries until it fits, then returns an `AQL.Reply`: the resolved data, and the query as run. A query can resolve an object a few fields at a time, by different prompts or models.

```mermaid
---
title: From a line to a reply
---
flowchart LR
  line["a line said to a bot"] -->|parse| acl["acl: Command"]
  acl -->|bind, under the config| ail["ail: AIL"]
  ail -->|resolve| pieces["Pieces"]
  pieces -->|run| reply["Reply"]
  ail -->|about| aql["aql: AQL"]
  schema["json schema"] --> aql
  aql -->|run, uvx/aql.py| answer["AQL.Reply"]
```

<a id="runtime"></a>

## Runtime

The harness runs across the host, the omnibus and uvx, which keeps pydantic-ai out of libtkt; see [Runtime](https://mattvonrocketstein.github.io/tkt/runtime/).

<a id="mchat"></a>

## mchat: a conversation with a model

An mchat keeps its context between turns, where an instruction starts fresh each time. It's named by the urn of the model or agent it talks to, and stays open until it's closed. See [mchat/service.py](mchat/service.py).

```text
urn:tkt:model:ollama:qwen3:latest
urn:tkt:model:claude:opus
urn:tkt:agent:qwen3
```

The `mchat` service holds one list of mchats, shared by every client, and loses them all when it stops. How it talks depends on what the urn names:

| #   | Urn names                                     | Talks through                                          |
| --- | --------------------------------------------- | ------------------------------------------------------ |
| M1  | a `claude` model, or a cli agent              | one `claude` process, kept running for the whole mchat |
| M2  | any other backend's model, or a non-cli agent | that backend's http api, a turn at a time              |

Clients speak json lines over tcp:

| Direction | Messages                                                                                                                  |
| --------- | ------------------------------------------------------------------------------------------------------------------------- |
| in        | `list`, `open`, `say`, `close`, `clear`                                                                                   |
| out       | `hello` with each mchat and its transcript, then `open`, `said`, `typing`, `thinking`, `error` and `close` as they happen |

A `say` may carry `about`, the urn its text concerns.

The widget opens on an mchat, and an agent chip's mchat button opens the same one:

```text
/harness/mchat          # the widget
/harness/mchat/qwen3    # the widget, open on agent qwen3's model
```

In the widget's `#mchat` channel: `list`, `open <model>`, `close <model>`.

## CLI

- `tkt harness aql-query <schema> [-p <prompt>] [-f <fields>] [-m <model>] [-k <known>] [--whole]`

  Ask a model for some fields of a json schema, from the input on stdin; the response says which are still pending.

- `tkt harness aql-validate <schema> [-f <fields>] [--whole]`

  Check a json object on stdin against a schema: the fields it has, or with --whole, all of them.

- `tkt harness aql-show <schema> [-f <fields>] [--whole]`

  The schema a model is held to for these fields, as pydantic writes it.

- `tkt harness aql-where`

  Where src:plugin:harness:uvx/aql.py runs from, the uv that runs it, and the default model.

- `tkt harness mchat-up`

  The mchat service in the foreground, on its port from the config; the mchat service runs this.

## Web UI

This plugin does not contribute a [Web UI](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-web).

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:harness
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method   | Route                                                                                                                                 | Summary                                                                                                  |
| -------- | ------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------- |
| GET      | `/harness/board` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                      | The board from the plugin's config, which the dboard plugin's script draws.                              |
| GET      | `/harness/`: `urn:tkt:plugin:harness` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | The tabbed page; its card carries its marks, since the card becomes the whole page.                      |
| GET      | `/agents/`                                                                                                                            |                                                                                                          |
| GET      | `/classifiers/`                                                                                                                       |                                                                                                          |
| GET      | `/engines/`                                                                                                                           |                                                                                                          |
| GET      | `/mchat/`                                                                                                                             |                                                                                                          |
| GET      | `/mchat/<name>`                                                                                                                       | The widget open on an agent, which chats as the agent runs; 404 for no such agent, or one with no model. |
| GET      | `/models/`                                                                                                                            |                                                                                                          |
| GET      | `/prompts/`                                                                                                                           |                                                                                                          |
| GET      | `/roles/`                                                                                                                             |                                                                                                          |
| JSON-RPC | `harness.*`                                                                                                                           | Each method's params are in `rpc.describe`.                                                              |

<a id="prompts"></a>

## Prompts

Its [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts):

| Prompt   | File                                       |
| -------- | ------------------------------------------ |
| instruct | [prompts/instruct.md](prompts/instruct.md) |

<a id="roles"></a>

## Roles

This plugin does not contribute [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles).

<a id="tools"></a>

## Tools

| Tool       | Effect                                                                                                    |
| ---------- | --------------------------------------------------------------------------------------------------------- |
| `dispatch` | A resource or a section of one run as the request it is, refused when it is a fragment.                   |
| `instruct` | A resource or a section of one acted on as the instructions given with it say.                            |
| `heal`     | A ticket done as it asks, the work checked within reason and the checks described, and the ticket closed. |

<a id="actions"></a>

## Actions

This plugin does not contribute [actions](https://mattvonrocketstein.github.io/tkt/plugins/jobs/#domain-model).

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "The agents and classifiers other plugins run by name, and one run of an agent.",
  "kinds": {
    "tool": {
      "icon": "wrench"
    }
  },
  "requires": {
    "tools": [
      "uv"
    ]
  },
  "shortcut": [
    {
      "key": "i",
      "call": "instruct",
      "label": "instruct",
      "hint": "give the harness an instruction"
    },
    {
      "key": "r r",
      "call": "randomRole",
      "label": "random role",
      "hint": "land at a role picked at random, in the mcp browser"
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "instruct.js",
        "random.js"
      ]
    }
  ],
  "menu": [
    {
      "label": "Harness",
      "icon": "robot",
      "group": "agents"
    }
  ],
  "grants": {
    "harness/web": {
      "description": "search the web and fetch its pages",
      "instructions": "To search the web, fetch https://lite.duckduckgo.com/lite/?q= followed by the search words joined by +, then fetch the result pages worth reading.",
      "capabilities": [
        {
          "web": true
        }
      ]
    },
    "harness/tkt": {
      "description": "run the tkt command: read and change tickets and wiki pages",
      "capabilities": [
        {
          "commands": [
            "tkt"
          ]
        }
      ]
    }
  },
  "agents": {
    "instruct": {
      "backend": "cli",
      "template": "anthropic/claude",
      "model": "opus",
      "prompt": "@{plugin_dir}/prompts/instruct.md",
      "timeout": 900,
      "tags": [
        "claude"
      ],
      "grants": [
        "project/read",
        "project/write",
        "project/automation",
        "project/shell",
        "jobs/write",
        "harness/web",
        "harness/tkt",
        "mcp/gateway",
        "mcp/git/read-only",
        "mcp/skills"
      ]
    },
    "qwen3": {
      "backend": "ollama",
      "tags": [
        "local"
      ],
      "model": "qwen3:latest",
      "timeout": 900
    }
  },
  "classifiers": {
    "qwen2.5": {
      "backend": "ollama",
      "tags": [
        "local"
      ],
      "model": "qwen2.5:1.5b"
    }
  },
  "board": {
    "label": "Harness",
    "grid": {
      "columns": 3
    },
    "containers": [
      {
        "type": "harness",
        "concern": "agents",
        "label": "Agents",
        "src": "/ext/tkt/plugin/harness/?filter=agents&format=json",
        "href": "/harness/agents"
      },
      {
        "type": "harness",
        "concern": "models",
        "label": "Models",
        "src": "/ext/tkt/plugin/harness/?filter=models&format=json",
        "href": "/harness/models"
      },
      {
        "type": "harness",
        "concern": "engines",
        "label": "Engines",
        "src": "/ext/tkt/plugin/harness/?filter=engines&format=json",
        "href": "/harness/engines"
      },
      {
        "type": "harness",
        "concern": "classifiers",
        "label": "Classifiers",
        "src": "/ext/tkt/plugin/harness/?filter=classifiers&format=json",
        "href": "/harness/classifiers"
      },
      {
        "type": "harness",
        "concern": "roles",
        "label": "Roles",
        "src": "/ext/tkt/plugin/harness/?filter=roles&format=json",
        "href": "/harness/roles"
      }
    ]
  },
  "source_lines": 1000
}
```

</details>

<a id="schema"></a>

## Schema

The plugin's config schema[^schema]:

<details><summary>Schema reference</summary>

<div class="schema-ref" markdown="1">

<p class="schema-def"><a id="schema-harness"></a>Harness plugin</p>

The harness plugin's part of tkt config: plugins.harness, over the plugin schema all plugins share.

| Property      | Type                                           | Default | Description                                                                                                                                                                                                                                                                                                                            |
| ------------- | ---------------------------------------------- | ------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `description` | `string`                                       |         | What the plugin is for, in markdown; its page in plugman shows it.                                                                                                                                                                                                                                                                     |
| `init`        | `array of enum (of string)`                    |         | What tkt init runs of the plugin's command: init on every init, demo as init --demo on init --demo, build as init --build. A plugin that lists none is not run.                                                                                                                                                                        |
| `main`        | `string`                                       |         | The url of the plugin's main view, which its docs link to; defaults to its own page when a menu entry has no url, else its first menu url.                                                                                                                                                                                             |
| `route`       | `string`                                       |         | The short path the plugin's pages are served at from the site's root, as /w for wiki; defaults to /<name>. It must not be one of fossil's own pages or one of the hub's paths.                                                                                                                                                         |
| `enabled`     | `boolean`                                      | `true`  | Whether the plugin is in use on this tracker.                                                                                                                                                                                                                                                                                          |
| `core`        | `boolean`                                      | `false` | A core plugin cannot be disabled; enabled false is ignored.                                                                                                                                                                                                                                                                            |
| `requires`    | [Requires](#schema-requires)                   |         | What an enabled plugin needs from the host, checked by its command, tkt init and tkt start.                                                                                                                                                                                                                                            |
| `cli_name`    | `string`                                       |         | The word after tkt that runs this plugin's command; defaults to the plugin's folder name.                                                                                                                                                                                                                                              |
| `kind`        | `string`                                       |         | The kind its urns name, as in urn:tkt:<kind>:<id>; defaults to the plugin's folder name.                                                                                                                                                                                                                                               |
| `urn_browser` | `boolean`                                      | `false` | Whether its kind is a branch of the urn browser.                                                                                                                                                                                                                                                                                       |
| `menu`        | array of [Menu entry](#schema-menu-entry)      |         | Menu                                                                                                                                                                                                                                                                                                                                   |
| `shortcut`    | array of [Shortcut](#schema-shortcut)          |         | Keys this plugin owns on every page; tkt init gathers them from all plugins, the first to claim a key winning.                                                                                                                                                                                                                         |
| `sections`    | array of [sections](#schema-sections)          |         | Buttons on each section of a ticket or wiki page: each runs its bot on that section and places the reply there, through session.bot_note.                                                                                                                                                                                              |
| `routes`      | [Routes](#schema-routes)                       |         | Views this plugin's pages give urns of any kind, by kind then view name: a page address with {id} for the urn's id, encoded whole, or {path} for it as a path. A kind's own routes win. src: {symbolist: /ext/tkt/plugin/planner/symbolist?at={id}} routes urn:tkt:src:git::a.py#L3;view=symbolist.                                    |
| `menu_groups` | [Menu groups](#schema-menu-groups)             |         | Dropdowns of the main menu, by the key menu entries name as their group; the first plugin to declare a key wins.                                                                                                                                                                                                                       |
| `actions`     | array of [Action](#schema-action)              |         | Buttons in the web ui that run commands on the server.                                                                                                                                                                                                                                                                                 |
| `agents`      | [Agents](#schema-agents)                       |         | Agents by name, for agent and an action's agent to pick from; each gets a bot of its own in the irc plugin.                                                                                                                                                                                                                            |
| `agent`       | `string` or `array of string`                  |         | This plugin's default agent for its skill and prompt actions, over the project's.                                                                                                                                                                                                                                                      |
| `classifiers` | [Classifiers](#schema-classifiers)             |         | Classifier commands by name, for classifier and an action's classifier to pick from. Every enabled plugin's are gathered under the harness plugin's, whose own win.                                                                                                                                                                    |
| `tools`       | [Tools](#schema-tools)                         |         | Settings for harness tools, by tool name. Every enabled plugin's are gathered under the harness plugin's, whose own win.                                                                                                                                                                                                               |
| `classifier`  | `string` or `array of string`                  |         | This plugin's default classifier for its actions with verdicts, over the project's.                                                                                                                                                                                                                                                    |
| `skin`        | array of [Skin](#schema-skin)                  |         | Stylesheets and scripts for fossil's built-in pages.                                                                                                                                                                                                                                                                                   |
| `fields`      | [Fields](#schema-fields)                       |         | Columns this plugin adds to the ticket table, by name; tkt init writes them into fossil's ticket schema. A name tkt's own table has is ignored.                                                                                                                                                                                        |
| `statuses`    | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `subsystems`  | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `types`       | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `priorities`  | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `severities`  | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `resolutions` | `array of string`                              |         | Choices to add to a ticket field's form: statuses for status, subsystems for subsystem, and likewise types, priorities, severities and resolutions. tkt init puts any missing ones at the top of the field's list in ticket-common. A nearer config layer's list replaces a farther one's; removing a name here leaves it on the form. |
| `services`    | [Services](#schema-services)                   |         | Processes tkt starts or watches beside its server, by name; every plugin's services merge into one set.                                                                                                                                                                                                                                |
| `websocket`   | [Websocket](#schema-websocket)                 |         | What the hub shows of this plugin's websocket.js, its socket on the hub; any other key is the socket's own config, which it reads from TKT_SOCKET_CONFIG.                                                                                                                                                                              |
| `mcp`         | [MCP](#schema-mcp)                             |         | What this plugin gives the mcp plugin's gateway; read only while the mcp plugin is enabled.                                                                                                                                                                                                                                            |
| `templates`   | [Command templates](#schema-command-templates) |         | Command templates by name, each name led by the plugin that defines it, for a cli agent or classifier to name: a cmd with {grants} and {extra} beside the other placeholders, {system} where it takes an agent's prompt, and the filter its output needs.                                                                              |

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

Agents by name, for agent and an action's agent to pick from; each gets a bot of its own in the irc plugin.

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

<p class="schema-def"><a id="schema-command-templates"></a>Command templates</p>

Command templates by name, each name led by the plugin that defines it, for a cli agent or classifier to name: a cmd with {grants} and {extra} beside the other placeholders, {system} where it takes an agent's prompt, and the filter its output needs.

| Property   | Type                                             | Default | Description |
| ---------- | ------------------------------------------------ | ------- | ----------- |
| *any name* | [Command templates](#schema-command-templates-2) |         |             |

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

<p class="schema-def"><a id="schema-command-templates-2"></a>Command templates</p>

| Property           | Type              | Default | Description |
| ------------------ | ----------------- | ------- | ----------- |
| `cmd` *(required)* | `string`          |         |             |
| `filter`           | `string or array` |         |             |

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
  "title": "Harness plugin",
  "description": "The harness plugin's part of tkt config: plugins.harness, over the plugin schema all plugins share.",
  "$ref": "../plugman/tkt.schema.json#/$defs/plugin",
  "x-defaultProperties": [
    "agents",
    "classifiers"
  ],
  "properties": {
    "agents": {
      "title": "Agents",
      "description": "Agents by name, for agent and an action's agent to pick from; each gets a bot of its own in the irc plugin.",
      "type": "object",
      "propertyNames": {
        "$ref": "../plugman/tkt.schema.json#/$defs/agentName"
      },
      "additionalProperties": {
        "x-switcherInput": "select-inline",
        "anyOf": [
          {
            "$ref": "../plugman/tkt.schema.json#/$defs/agentCommand"
          },
          {
            "title": "Agent",
            "x-switcherTitle": "Backend",
            "type": "object",
            "required": [
              "backend"
            ],
            "properties": {
              "backend": {
                "title": "Backend",
                "description": "cli, or the name of an inference service.",
                "type": "string"
              },
              "cmd": {
                "$ref": "../plugman/tkt.schema.json#/$defs/agentCommand"
              },
              "template": {
                "title": "Template",
                "description": "For the cli backend, in place of cmd: the name of a command template, led by the plugin that defines it, such as anthropic/claude, whose cmd and filter this agent runs with its extra filled in.",
                "type": "string"
              },
              "grants": {
                "title": "Grants",
                "description": "The grants a run of this agent may be given, each by its name, such as project/read.",
                "type": "array",
                "items": {
                  "type": "string"
                }
              },
              "extra": {
                "title": "Extra",
                "description": "More words for a template's {extra}, such as flags of this agent's own.",
                "type": "array",
                "items": {
                  "type": "string"
                }
              },
              "model": {
                "title": "Model",
                "description": "For an inference backend: the model it serves.",
                "type": "string"
              },
              "prompt": {
                "title": "Prompt",
                "description": "A prompt of the agent's own, as an action's prompt is given: its text, an @ reference to a file, its {plugin_dir} and {project} filled in and a relative path taken from the plugin's folder, or a urn, which is dereferenced.",
                "type": "string",
                "minLength": 1,
                "x-format": "textarea"
              },
              "tags": {
                "title": "Tags",
                "type": "array",
                "items": {
                  "type": "string"
                }
              },
              "timeout": {
                "title": "Timeout",
                "description": "Seconds a run of this agent may take when the caller sets none; 300 when unset.",
                "type": "integer",
                "minimum": 1
              }
            }
          }
        ]
      }
    },
    "classifiers": {
      "$ref": "../plugman/tkt.schema.json#/$defs/classifiers"
    },
    "templates": {
      "title": "Command templates",
      "description": "Command templates by name, each name led by the plugin that defines it, for a cli agent or classifier to name: a cmd with {grants} and {extra} beside the other placeholders, {system} where it takes an agent's prompt, and the filter its output needs.",
      "type": "object",
      "additionalProperties": {
        "type": "object",
        "required": [
          "cmd"
        ],
        "properties": {
          "cmd": {
            "type": "string"
          },
          "filter": {
            "type": [
              "string",
              "array"
            ]
          }
        }
      }
    },
    "tools": {
      "$ref": "../plugman/tkt.schema.json#/$defs/tools"
    }
  }
}
```

</details>
</details>

<a id="references"></a>

## References

[^schema]: [plugins/harness/tkt.schema.json](https://github.com/mattvonrocketstein/tkt/blob/main/plugins/harness/tkt.schema.json)
