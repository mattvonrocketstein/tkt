<!-- generated from docs/plugins/planner.md.j2 by make docs; edit that file instead -->

# planner

Planning statuses for tickets: Backlog, Elaboration and Grooming.

See also [ticket](../ticket/README.md) for tickets themselves, and [kanban](../kanban/README.md), whose columns are statuses.

## CLI

- `tkt planner microscope <id> [-a <agent>] [--dry]`

  Write a ticket's microscope_data field: keep the records there that fit the schema, ask the microscope tool for them again and any missing, and replace each passage elsewhere that only records one with a hint pointing there.

- `tkt planner research <urn> [-q <ask>] [-a <agent>] [--concept] [--json]`

  Research anything a urn names, a ticket, a page or a section of one, with every urn its text names read in: as a topic of the project, from its files, or with concept as a concept, from the web; print the answer as markdown.

- `tkt planner critique <urn> [-q <ask>] [-a <agent>] [--json]`

  Judge what anything a urn names proposes or points at, a dependency, design or claim, as research does, and print the verdict and its evidence as markdown.

## Web UI

**Microscope** on a ticket finds where it meets files, config, pages and other tickets, and keeps them in its `microscope_data` field, drawn as a card.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/microscope-dark.png"><img src="../../docs/img/shots/microscope-dark.png" width="520" alt="Microscope"></a><br><sub>Microscope</sub></td></tr>
</table>

<a id="symbolist"></a>
**Symbolist** turns a source file's page (`/gitfs/<path>`) into a code browser. The text is highlighted by [Prism](https://prismjs.com/), and each name in it is a link: click a use to jump to where it is defined, or click a definition to list its usages in files of the same language. Definitions come from [Universal Ctags](https://ctags.io/), run over the repo's tracked files on each click and ranked by what the file imports and includes; the omnibus carries its own ctags, built with [cosmocc](https://github.com/jart/cosmopolitan) and [jansson](https://github.com/akheron/jansson). Structural search uses [ast-grep](https://ast-grep.github.io/), in a pinned docker image.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/symbolist-dark.png"><img src="../../docs/img/shots/symbolist-dark.png" width="520" alt="Symbolist"></a><br><sub>Symbolist: the usages of a definition</sub></td></tr>
</table>

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:planner
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method   | Route                                                                                                                       | Summary                                                                                                                                                                                                                                          |
| -------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST     | `/symbolist/`                                                                                                               | One point, posted as json in the form's point field; the page's script runs the xref search for ?xref.                                                                                                                                           |
| GET      | `/symbolist/`                                                                                                               | A symbol's page for symbol, a file's for path, else how to reach either; fossil takes a name param as the page's own path, so the symbol cannot be name.                                                                                         |
| GET      | `/symbolist/callgraph.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | A definition's callers and callees in this repo as OpenWiki's graph json, by its callgraph module.                                                                                                                                               |
| GET      | `/symbolist/<path:path>`                                                                                                    | A file's symbolist view, its project path below this page, with a symbol of it in symbol or its lines in line, 10 or 10-20, as urn:tkt:src:fs::<path>#L10;view=symbolist routes it; path in the query serves a path fossil refuses below a page. |
| JSON-RPC | `planner.*`                                                                                                                 | Each method's params are in `rpc.describe`.                                                                                                                                                                                                      |

<a id="prompts"></a>

## Prompts

Its [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts):

| Prompt         | File                                                           |
| -------------- | -------------------------------------------------------------- |
| 10-status      | [prompts/10-status.prompt](prompts/10-status.prompt)           |
| 20-triage      | [prompts/20-triage.prompt](prompts/20-triage.prompt)           |
| 30-tags        | [prompts/30-tags.prompt](prompts/30-tags.prompt)               |
| guess-empties  | [prompts/guess-empties.prompt](prompts/guess-empties.prompt)   |
| mermaid-style  | [prompts/mermaid-style.md](prompts/mermaid-style.md)           |
| microscope     | [prompts/microscope.md](prompts/microscope.md)                 |
| section-links  | [prompts/section-links.prompt](prompts/section-links.prompt)   |
| ticket-janitor | [prompts/ticket-janitor.prompt](prompts/ticket-janitor.prompt) |
| ticket-split   | [prompts/ticket-split.prompt](prompts/ticket-split.prompt)     |
| update-facts   | [prompts/update-facts.prompt](prompts/update-facts.prompt)     |

<a id="roles"></a>

## Roles

Its [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles):

| Role         | File                                                         |
| ------------ | ------------------------------------------------------------ |
| Critic       | [roles/critic.md](roles/critic.md)                           |
| Formalizer   | [roles/formalizer.md](roles/formalizer.md)                   |
| Mapper       | [roles/mapper.md](roles/mapper.md)                           |
| Metalinguist | [roles/metalinguist.md](roles/metalinguist.md)               |
| Skeleton     | [roles/skeleton.md](roles/skeleton.md)                       |
| User Story   | [roles/user-story.md](roles/user-story.md)                   |
| Judge        | [judge/roles/judge.md](judge/roles/judge.md)                 |
| Symbolist    | [symbolist/roles/symbolist.md](symbolist/roles/symbolist.md) |

<a id="tools"></a>

## Tools

| Tool               | Effect                                                                                                                                                                                                     |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `critic`           | A verdict, adopt to reject, on a dependency, design or claim, with the evidence for it from the web and the project, each claim cited, the options compared each with a verdict, and what would change it. |
| `diagrammer`       | One mermaid diagram of what is asked, drawn from the conversation or the ticket or page it is about.                                                                                                       |
| `microscope`       | The points of a ticket, plan or change: where its text meets files, config, pages and other tickets, each by urn, as json records, and the passages elsewhere in it that only record one.                  |
| `research_concept` | What a concept is, a library, tool, technique, standard or term, how it is used and what else does the same, from the web, each claim cited.                                                               |
| `research_topic`   | Where a topic lives in the project, its files, tickets and pages, and what they say of it, each claim cited.                                                                                               |
| `skeleton`         | One structured design of what is asked: an algorithmic skeleton, pseudocode, state machine or outline, as fenced pseudocode, a bullet list, or mermaid.                                                    |
| `user_story`       | One user story, As-a / I-want / So-that with one Given-When-Then scenario, for the ticket or ask it is given, as markdown.                                                                                 |
| `judge`            | A relevance verdict on a piece of markdown advice: whether it is correct, applicable, timely and superseded, each a boolean with a one-line why.                                                           |

<a id="actions"></a>

## Actions

Its [actions](https://mattvonrocketstein.github.io/tkt/actions/):

| Action         | Name                | Shows on                             | Runs    |
| -------------- | ------------------- | ------------------------------------ | ------- |
| Microscope     | `ticket-microscope` | `urn:tkt:ticket:*`                   | command |
| Clean up       | `ticket-clean`      | `urn:tkt:ticket:*`                   | prompt  |
| Split ticket   | `ticket-split`      | `urn:tkt:ticket:*`                   | prompt  |
| Elaborate      | `ticket-elaborate`  | `urn:tkt:ticket:*`                   | steps   |
| Update Facts   | `update-facts`      | `urn:tkt:ticket:*`, `urn:tkt:wiki:*` | prompt  |
| Guess Empties  | `guess-empties`     | `urn:tkt:ticket:*`, `urn:tkt:wiki:*` | steps   |
| Update Links   | `section-links`     | `urn:tkt:ticket:*`, `urn:tkt:wiki:*` | prompt  |
| Symbolist xref | `symbolist-xref`    |                                      | rpc     |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="base-container"></a>

## Base Container

| Image                         | Base                                                | Adds                                                    | Size   |
| ----------------------------- | --------------------------------------------------- | ------------------------------------------------------- | ------ |
| `tkt-planner-ast-grep:0.51.3` | [python:3.12-slim](https://hub.docker.com/_/python) | [ast-grep](https://github.com/ast-grep/ast-grep) 0.51.3 | 277 MB |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "Planning statuses for tickets: Backlog, Elaboration and Grooming.",
  "tools": {
    "critic": {
      "agent": "opus"
    },
    "research_concept": {
      "agent": "opus"
    },
    "research_topic": {
      "agent": "opus"
    }
  },
  "statuses": [
    "Backlog",
    "Elaboration",
    "Grooming"
  ],
  "fields": {
    "microscope_data": {
      "type": "TEXT",
      "description": "the ticket's microscope points, as a json array of records by microscope.schema.json"
    }
  },
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "microscope.js",
        "diagrams.js",
        "metadata.js",
        "topo/ui.js",
        "symbolist/link.js",
        "symbolist/browse.js",
        "symbolist/callgraph.js"
      ],
      "css": [
        "topo/ui.css",
        "symbolist/browse.css",
        "symbolist/callgraph.css"
      ]
    }
  ],
  "actions": [
    {
      "name": "ticket-microscope",
      "label": "Microscope",
      "hint": "Open this ticket under the microscope",
      "icon": "microscope",
      "urn": "urn:tkt:ticket:*",
      "command": "tkt planner microscope \"$TKT_TICKET\""
    },
    {
      "name": "ticket-clean",
      "group": "rsrc",
      "label": "Clean up",
      "icon": "brush",
      "urn": "urn:tkt:ticket:*",
      "prompt": "@{plugin_dir}/prompts/ticket-janitor.prompt"
    },
    {
      "name": "ticket-split",
      "group": "rsrc",
      "label": "Split ticket",
      "icon": "arrows-split",
      "urn": "urn:tkt:ticket:*",
      "prompt": "@{plugin_dir}/prompts/ticket-split.prompt"
    },
    {
      "name": "ticket-elaborate",
      "group": "rsrc",
      "label": "Elaborate",
      "icon": "sparkles",
      "urn": "urn:tkt:ticket:*",
      "uvx": "urn:tkt:src:plugin:harness:uvx/aql.py",
      "steps": [
        {
          "name": "status",
          "fields": {
            "status": [
              "Open",
              "WIP",
              "Closed"
            ],
            "why": "the reason for the status, in one sentence"
          },
          "prompt": "@{plugin_dir}/prompts/10-status.prompt"
        },
        {
          "name": "triage",
          "fields": {
            "type": null,
            "priority": null,
            "severity": null
          },
          "prompt": "@{plugin_dir}/prompts/20-triage.prompt"
        },
        {
          "name": "tags",
          "fields": {
            "tags": null
          },
          "prompt": "@{plugin_dir}/prompts/30-tags.prompt"
        }
      ],
      "verdict": {
        "field": "status",
        "map": {
          "WIP": "wip",
          "Open": "open",
          "Closed": "resolved"
        },
        "else": "unsure",
        "why": "why"
      },
      "verdicts": [
        "wip",
        "open",
        "resolved",
        "unsure"
      ]
    },
    {
      "name": "update-facts",
      "group": "rsrc",
      "label": "Update Facts",
      "icon": "refresh",
      "urn": [
        "urn:tkt:ticket:*",
        "urn:tkt:wiki:*"
      ],
      "prompt": "@{plugin_dir}/prompts/update-facts.prompt"
    },
    {
      "name": "guess-empties",
      "group": "rsrc",
      "label": "Guess Empties",
      "icon": "keyframe",
      "listed": false,
      "urn": [
        "urn:tkt:ticket:*",
        "urn:tkt:wiki:*"
      ],
      "uvx": "urn:tkt:src:plugin:harness:uvx/aql.py",
      "write": true,
      "steps": [
        {
          "name": "guess",
          "empties": true,
          "prompt": "@{plugin_dir}/prompts/guess-empties.prompt"
        }
      ]
    },
    {
      "name": "section-links",
      "group": "rsrc",
      "label": "Update Links",
      "icon": "link",
      "urn": [
        "urn:tkt:ticket:*",
        "urn:tkt:wiki:*"
      ],
      "prompt": "@{plugin_dir}/prompts/section-links.prompt"
    }
  ],
  "urn_actions": [
    {
      "name": "guess-empties",
      "label": "Guess Empties",
      "icon": "keyframe",
      "urn": [
        "urn:tkt:ticket:*",
        "urn:tkt:wiki:*"
      ],
      "tags": [
        "content"
      ],
      "ui": "planner.guess-empties",
      "steps": [
        {
          "name": "guess",
          "urn": "{urn};tool=js:planner.guess-empties"
        }
      ]
    },
    {
      "name": "diagram",
      "label": "Diagram",
      "hint": "Have the diagrammer bot draw this",
      "icon": "chart-bubble",
      "ui": {
        "extends": "ui.bot",
        "bot": "diagrammer",
        "sinks": [
          "draft",
          "note",
          "in-situ"
        ]
      },
      "urn": [
        "urn:tkt:(ticket|wiki):*",
        "urn:tkt:(ticket|wiki):*:*:/*",
        "urn:tkt:ticket:*:/*"
      ],
      "tags": [
        "tools",
        "submenu"
      ]
    },
    {
      "name": "critique",
      "label": "Critique",
      "icon": "gavel",
      "hint": "Have the critic bot review it for gaps, risks and unclear points",
      "ui": {
        "extends": "ui.bot",
        "bot": "critic",
        "sinks": [
          "draft",
          "note"
        ]
      },
      "urn": [
        "urn:tkt:(ticket|wiki):*",
        "urn:tkt:(ticket|wiki):*:*:/*",
        "urn:tkt:ticket:*:/*"
      ],
      "tags": [
        "tools"
      ]
    }
  ],
  "mcp": {
    "prompts": {
      "story-split": "@github:deanpeters/product-manager-prompts@c3b91dba8f7782fac72c7aa340b98d6554b1f3ec:prompts/user-story-splitting-prompt-template.md"
    }
  }
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
