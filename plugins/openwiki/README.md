<!-- generated from docs/plugins/openwiki.md.j2 by make docs; edit that file instead -->

# openwiki

[OpenWiki](https://github.com/langchain-ai/openwiki) as generated docs for the project: claude writes and updates the wiki through OpenWiki's skill and MCP server. Everything lives in the openwiki workspace, `.tkt/openwiki`:

| Path                             | What it is                                                                        | Committed                           |
| -------------------------------- | --------------------------------------------------------------------------------- | ----------------------------------- |
| `wiki/`                          | The wiki cache, regenerated on demand                                             | Optional, so others need not run it |
| `checkout/`                      | OpenWiki's working copy: a throwaway clone of the project, refreshed by every run | Never                               |
| `seed/`, `state/`, `visualizer/` | The seed, OpenWiki's state, the visualizer's export                               | Never                               |

```bash
tkt openwiki init --provision
tkt openwiki step
```

OpenWiki's MCP server is a guest of the [mcp](../mcp/README.md) gateway, and its brief comes from `plugins.openwiki.instructions`. It needs the [harness](../harness/README.md) and [anthropic](../anthropic/README.md) plugins.

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: Host, docker and .tkt/openwiki
---
flowchart LR
  subgraph host["HOST"]
    project["project (git)"]
    claude["claude"]
  end
  subgraph home["WORKSPACE: &lt;project&gt;/.tkt/openwiki"]
    clone["checkout/ (working copy)"] <-- "copy in, copy back" --> wiki["wiki/ (wiki cache)"] -- "export" --> viz["visualizer/"]
  end
  subgraph docker["DOCKER"]
    gateway["gateway.mcp.tkt"] -- "docker run -i" --> server["OpenWiki MCP"]
    cli["cli export"]
    web["web.openwiki.tkt"]
  end
  project -- "fetch, seed" --> clone
  claude -- "writes pages" --> clone
  claude -- "/mcp/groups/openwiki" --> gateway
  server -. "mount" .- clone
  cli -. "mount" .- wiki
  web -. "mount" .- viz
  wiki -. "git commit, optional" .-> project
```

The life of the wiki, by command: set up once, provisioned once, grown by steps, then kept up as the project moves.

```mermaid
---
title: "Project AutoDocs: Flow & Sync"
---
flowchart TB
  subgraph legend["KEY"]
    direction LR
    k1["$ command"]:::cmd ~~~ k2(["what it does"]):::effect ~~~ k3[/"people at work"/]:::human ~~~ k4[("files")]:::data ~~~ k5{"a check"}:::check
  end
  legend ~~~ setup
  subgraph setup["SETUP"]
    init["$ tkt init"]:::cmd --> owinit["$ tkt openwiki init"]:::cmd
    owinit --> build(["build the cli image, pull nginx"]):::effect
    build --> prep(["make the workspace if missing, refresh the working copy, draw the seed"]):::effect
    prep --> placeholder(["placeholder page: not provisioned"]):::effect
  end
  subgraph provision["PROVISION, once"]
    prov["$ tkt openwiki init --provision"]:::cmd --> gen(["claude generates a first, partial load"]):::effect
  end
  subgraph grow["GROW"]
    steps{"$ tkt openwiki steps<br/>any pending?"}:::check
    steps -- "yes" --> step["$ tkt openwiki step"]:::cmd
    step --> focused(["a focused update per step, up to --max-cost"]):::effect
    focused --> steps
  end
  share[/"optional: git commit .tkt/openwiki/wiki"/]:::human
  subgraph keep["KEEP UP"]
    dev[/"project devs commit"/]:::human --> behind["$ tkt openwiki status"]:::cmd
    behind --> late(["N commits behind"]):::effect
    late --> update["$ tkt openwiki update"]:::cmd
    update -- "and again" --> dev
  end
  subgraph corpus["REFINE THE CORPUS"]
    refine[/"wiki pages and tickets in tkt"/]:::human --> add["$ tkt openwiki add"]:::cmd
    add --> seed[("seed/: tkt_wiki/, tkt_tickets/")]:::data
  end
  placeholder --> prov
  gen --> steps
  steps -- "no" --> share
  share --> dev
  seed -. "read by every step and update" .-> grow
  classDef cmd font-family:monospace,stroke:#88c0d0,stroke-width:2px
  classDef effect font-style:italic,stroke-dasharray:3 3
  classDef human stroke:#ebcb8b,stroke-width:2px
  classDef data stroke:#a3be8c,stroke-width:2px
  classDef check font-family:monospace,stroke:#88c0d0
```

## CLI

- `tkt openwiki init [--build | --provision [-n]]`

  The quick setup: build and pull the images, make the workspace, its working copy and its seed, and the openwiki service's placeholder page; --build only builds; --provision has claude write the wiki from scratch, the long first run every other run needs, once, and resumes one cut short

- `tkt openwiki up`

  The openwiki service in the foreground: the visualizer's export of the wiki, or a page saying what to run before there is one; tkt serve runs this

- `tkt openwiki down`

  Stop the openwiki service

- `tkt openwiki ps`

  The openwiki service's containers

- `tkt openwiki status [--json]`

  Where the index stands: provisioned or not and what to run, pages, claims, openwiki's last update, any open run, the seed and the steps

- `tkt openwiki purge`

  Stop openwiki's containers and move .tkt/openwiki whole to the temp folder, so the next run starts from init

- `tkt openwiki update [-n] [--focus <area> [--pages <n>]]`

  Claude brings the wiki up to the project's last commit; --focus makes it one bounded pass that plans pages for that area alone, at most --pages of them, new and revised together; -n prints the claude command and runs nothing

- `tkt openwiki steps`

  The configured steps, each done or pending by the pages its done pattern finds and the pages its plan names

- `tkt openwiki step [<name> | repair [--page <page>] | --all [--max-cost <usd>]] [-n] [update options]`

  Run one step as a focused update, the options after it passed on: the step named, done or not, else a pending one at random; --all runs each pending step in turn until none is or the cost reaches --max-cost, plugins.openwiki.max_cost unless given; repair does what the openwiki: notes in the wiki's pages say, on every page holding one or the --page given

- `tkt openwiki add <folder>/<name>`

  Lay markdown from stdin into .tkt/openwiki/seed as <folder>/<name>.md, such as tkt_wiki/<page>, which the next run shows openwiki; prints its path

- `tkt openwiki seed [-n]`

  Draw the seed again into .tkt/openwiki/seed: the picked wiki pages under tkt_wiki, tickets' descriptions under tkt_tickets, keeping those already drawn or cited; every run does this first; -n lists them and writes nothing

- `tkt openwiki -- <openwiki args>`

  Openwiki with these arguments, in the working copy

## Web UI

**OpenWiki** in the Project menu shows the wiki's visualizer, the index's metadata, and OpenWiki's MCP tools, with **Provision** or **Step** in its menubar.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:openwiki
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                   | Summary                                                                                                                                                                   |
| ------ | ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/openwiki/status.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                                                                                                                                                           |
| GET    | `/openwiki/live.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>   | What the page draws again as the backend changes: whether a run holds the lock, the steps tab and the notice.                                                             |
| GET    | `/openwiki/`                                                                                                            |                                                                                                                                                                           |
| GET    | `/openwiki/page/<path:at>`                                                                                              | A page of the wiki, its urn's own address: the visualizer reading it, the page's subtitle its urn. A json file asked for under it, as a page's topo.json, is none of its. |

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

| Action    | Name                 | Shows on | Runs    |
| --------- | -------------------- | -------- | ------- |
| Provision | `openwiki-provision` |          | command |
| Step      | `openwiki-step`      |          | command |

<a id="mcp"></a>

## MCP

Its servers on the [mcp](https://mattvonrocketstein.github.io/tkt/plugins/mcp/) gateway:

| Server     | Transport | Runs     |
| ---------- | --------- | -------- |
| `openwiki` | stdio     | `docker` |

<a id="base-container"></a>

## Base Container

| Image                    | Base                                                   | Adds                                                       | Size   |
| ------------------------ | ------------------------------------------------------ | ---------------------------------------------------------- | ------ |
| `tkt-openwiki/cli:0.9.0` | [node:22-bookworm-slim](https://hub.docker.com/_/node) | [openwiki](https://github.com/langchain-ai/openwiki) 0.9.0 | 891 MB |
| `nginx:1.27-alpine`      | [nginx:1.27-alpine](https://hub.docker.com/_/nginx)    |                                                            | 77 MB  |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "description": "OpenWiki leveraged for project autodocs, driven by tkt.  Wiki cache by default at `<project>/.tkt/openwiki/wiki`.",
  "grants": {
    "openwiki/pages": {
      "description": "write the wiki's pages, in the openwiki folder",
      "capabilities": [
        {
          "files": "openwiki",
          "write": true
        }
      ]
    },
    "openwiki/server": {
      "description": "call the openwiki MCP server",
      "capabilities": [
        {
          "mcp": "openwiki"
        }
      ]
    },
    "openwiki/commands": {
      "description": "read the repository with git, and list and count files",
      "capabilities": [
        {
          "commands": [
            "git rev-parse",
            "git diff",
            "git ls-files",
            "git log",
            "git show",
            "git status",
            "git -C * rev-parse *",
            "git -C * diff *",
            "git -C * ls-files *",
            "git -C * log *",
            "git -C * show *",
            "git -C * status *",
            "ls",
            "wc"
          ]
        }
      ]
    },
    "openwiki/skill": {
      "description": "use the openwiki skill, from its plugin folder",
      "capabilities": [
        {
          "skills": "{plugin}"
        }
      ]
    }
  },
  "init": [
    "init",
    "build"
  ],
  "menu": [
    {
      "label": "OpenWiki",
      "icon": "openwiki",
      "group": "project"
    }
  ],
  "shortcut": [
    {
      "key": "o",
      "url": "/openwiki",
      "label": "openwiki",
      "hint": "the project's generated docs: their steps, state and visualizer"
    }
  ],
  "actions": [
    {
      "name": "openwiki-provision",
      "label": "Provision",
      "icon": "player-play",
      "scope": "plugin",
      "command": "tkt openwiki init --provision"
    },
    {
      "name": "openwiki-step",
      "label": "Step",
      "icon": "refresh",
      "scope": "plugin",
      "command": "tkt openwiki step"
    }
  ],
  "services": {
    "openwiki": {
      "label": "OpenWiki",
      "description": "The OpenWiki visualizer over the project's generated wiki, or a page saying what to run before there is one, served by the hub's ingress under `/_/openwiki/viz/`.",
      "enabled": true,
      "type": "managed",
      "cmd": [
        "tkt",
        "openwiki",
        "up"
      ]
    }
  },
  "proxy": {
    "viz": "web.openwiki.tkt:80"
  },
  "kinds": {
    "openwiki": {
      "icon": "hexagon-letter-o",
      "icon_plugin": "openwiki"
    }
  },
  "skin": [
    {
      "pages": [
        "*"
      ],
      "css": [
        "ref-openwiki.css"
      ],
      "js": [
        "actions.js",
        "chip.js"
      ]
    }
  ],
  "urn_actions": [
    {
      "name": "update",
      "label": "Page: Update",
      "icon": "player-play",
      "ui": {
        "extends": "openwiki.update"
      },
      "urn": [
        "urn:tkt:openwiki:*"
      ]
    },
    {
      "name": "search",
      "label": "Search",
      "hint": "Search the wiki from this page",
      "icon": "search",
      "ui": {
        "extends": "openwiki.search"
      },
      "urn": [
        "urn:tkt:openwiki:*"
      ],
      "tags": [
        "submenu"
      ]
    }
  ],
  "requires": {
    "plugins": [
      "harness",
      "anthropic"
    ],
    "tools": [
      "docker",
      "claude"
    ],
    "assert": [
      "docker compose version"
    ]
  },
  "version": "0.9.0",
  "servers": {
    "openwiki": {
      "transport": "stdio",
      "session_mode": "stateful",
      "command": "docker",
      "args": [
        "run",
        "--rm",
        "-i",
        "--init",
        "--network",
        "none",
        "--user",
        "{uid}:{gid}",
        "--label",
        "com.docker.compose.project={compose_project}",
        "-e",
        "GIT_CONFIG_COUNT=1",
        "-e",
        "GIT_CONFIG_KEY_0=safe.directory",
        "-e",
        "GIT_CONFIG_VALUE_0=*",
        "-w",
        "{project}/.tkt/openwiki/checkout",
        "-v",
        "{project}/.tkt/openwiki/checkout:{project}/.tkt/openwiki/checkout",
        "-v",
        "{project}/.tkt/openwiki/state:/home/openwiki/.openwiki",
        "tkt-openwiki/cli:{version}",
        "mcp",
        "--host",
        "claude"
      ]
    }
  },
  "agents": {
    "openwiki": {
      "backend": "cli",
      "template": "anthropic/claude",
      "model": "sonnet",
      "timeout": 10800,
      "tags": [
        "claude",
        "openwiki"
      ],
      "grants": [
        "project/read",
        "openwiki/pages",
        "openwiki/server",
        "openwiki/commands",
        "openwiki/skill"
      ],
      "extra": [
        "--no-session-persistence"
      ]
    }
  },
  "prompts": {
    "generate": "Use the openwiki skill to initialize this repository's OpenWiki. The Git top-level is {root}. Run mode init to completion. {seeding}",
    "update": "Use the openwiki skill to update this repository's OpenWiki. The Git top-level is {root}. Run mode update to completion. {seeding}",
    "seeding": "Read openwiki/INSTRUCTIONS.md before planning. When you plan, give every page the tkt_wiki/ design pages that bear on its topic, if there are any, as seed paths beside its code paths, and list tkt_wiki/Lexicon.md for every page when it exists.",
    "focus": "Make this a deliberately focused update on {focus}: plan pages for that area alone, at most {pages} pages in the plan, new and revised together, so revise an existing page only where this area changes it and leave the rest for a later step, and set deferUnplannedClaimIssues to true on openwiki_submit_plan. Read what that area needs, not the whole repository. If the open run from before is still pending, finish it first.",
    "plan": "On openwiki_submit_plan, give every page you plan these fields as written, adding to any list you fill yourself: {plan}.",
    "named": "Plan these pages with their fields as written, beside any others the area needs: {named}.",
    "repair": "the notes openwiki left in these pages, each an HTML comment beginning openwiki: that says what is wrong and how to fix it: {notes}. Plan these pages alone, as revisions, and no new page. Do what each note says, and delete each note once it is done. For a broken link, decide from the page and the wiki whether to fix the href or restore its target. Never link into tkt_wiki/ or tkt_tickets/: those are seed folders that only this working copy has, so a link there is dead wherever the wiki is read. Point such a link at the wiki page that covers the topic, or keep its text and drop the link",
    "path": "Every new page this run plans goes under /openwiki/{path}/, this area's own folder, made if it is not there. That holds even where another folder already has pages on the topic: link to those pages from the new ones, and do not add new pages beside them."
  },
  "focus_pages": 3,
  "max_cost": 10,
  "steps": [
    {
      "name": "design",
      "instructions": [
        "tkt_wiki, the project's own design pages: one page per design area (vocabulary, system areas, diagrams), each synthesizing what the design pages state, citing them, and linking to the architecture and operations pages that cover the code behind it"
      ],
      "path": "design",
      "pages": 5
    },
    {
      "name": "layout",
      "instructions": [
        "where things are and how the project is built: the directory tree with its generated, vendored and dead-looking code marked; the build, test, lint, release and CI automation, target by target; the configuration files and environment variables, with where each is read; and where the docs live, which are generated and from what"
      ],
      "path": "layout"
    },
    {
      "name": "surface",
      "instructions": [
        "how people reach the code: the commands and subcommands with the flags that change behavior and where each is dispatched; every other way execution starts, such as binaries, main functions, routes, jobs, hooks and tests; the operations, each traced from its entry point to the code that does it, the user's first and then, in brief, the operator's: how the project is built, released and deployed and what CI runs, linking to the layout pages for the detail; and the pages, templates and UI components with the route or command that renders each; with a sequence diagram for an operation worth following end to end"
      ],
      "path": "surface"
    },
    {
      "name": "api",
      "instructions": [
        "what other programs call: HTTP endpoints, RPC methods and library exports, each with its handler, its request and response shapes, its auth, and whether it is public or internal"
      ],
      "path": "api"
    },
    {
      "name": "domain",
      "instructions": [
        "what the code is about and the shapes it works with: the project's own terms and what each means in code; the persisted entities, their tables, schemas and files on disk, with key fields and relations; the in-memory shapes that carry state between parts; and the formats the code parses or emits, each with its parser; with an entity-relationship diagram of the persisted entities"
      ],
      "path": "domain"
    },
    {
      "name": "runtime",
      "instructions": [
        "what runs, for how long, and alongside what: the long-running loops such as servers, watchers, event loops and pollers, with what drives each and how it exits; and the processes, threads, async tasks, locks, queues and shared state, with which part owns each and where races could occur; and how an error travels from where it is raised to where it is logged or shown; with a state diagram for each lifecycle worth one"
      ],
      "path": "runtime"
    },
    {
      "name": "ai-usage",
      "instructions": [
        "AI in the project, from both sides. What the project does with AI: where the code calls a model or runs an agent, with the provider, the model and how each is chosen; the prompts, tools, skills and permissions it gives them and where those are defined; and what bounds a run, such as timeouts, cost caps and sandboxes. And what an AI coding agent needs to work on this code: the instruction files written for agents and what they require; the commands to build, test and check a change; and the facts that most often lead an agent to a wrong assumption here, each with the pattern to follow instead"
      ],
      "path": "ai-usage"
    },
    {
      "name": "index",
      "instructions": [
        "lookups across the whole project: the types, functions, tables, config keys and constants that keep coming up, each with its kind, where it is defined and what it does; the external services, design-shaping libraries and internal modules everything imports; and the commands that help explore the code, each with what it shows"
      ],
      "path": "index"
    },
    {
      "name": "synthesis",
      "instructions": [
        "the project as a whole: diagrams of how its parts fit and how a request or a command flows through them, drawn from the wiki's other pages and the code; and what is still unexplained, with the contradictions between what the pages say"
      ],
      "path": "synthesis"
    },
    {
      "name": "pitfalls",
      "instructions": [
        "what most often leads someone changing this code to assume wrong: dependency and import traps, established patterns that are easy to break, the usual build and CI failures, runtime errors that recur, and the rules a change must follow, each with the code that shows it"
      ],
      "path": "pitfalls"
    },
    {
      "name": "workflows",
      "instructions": [
        "how a developer's task proceeds across the parts of the project: adding a feature from first edit to release, tracing a bug across component boundaries, refactoring safely with what to check for impact, and deploying with its order and its rollback, each as the steps taken and the files and commands they touch"
      ],
      "path": "dev-workflows"
    }
  ],
  "titles": {
    "api": "API",
    "ai-usage": "AI Usage"
  },
  "seed": {
    "pages": [
      "Lexicon",
      "System/",
      "SystemDiagrams/",
      "SystemDiagrams"
    ],
    "tickets": 12,
    "min_size": 300
  },
  "instructions": "# Project brief\n\n`tkt_wiki/` and `tkt_tickets/`, when present, are not code. They are the project's own written record, copied from its tracker, and either may be missing or empty:\n\n- `tkt_wiki/` holds the project's design pages, kept by its people and agents. They state intent, scope and vocabulary.\n- `tkt_tickets/` holds a sample of open and closed tickets: work in flight, known defects and plans. They are not behavior.\n\nRules for every page:\n\n- Where `tkt_wiki/Lexicon.md` exists and defines a term, use it, and avoid the words it lists under Avoid. Without it, use the terms the code and its docs use.\n- Where a design page states the intent or scope of what the page covers, say so and cite it as evidence (`repo://tkt_wiki/...`) beside the code that implements it. With no design page for an area, describe it from the code alone; do not guess at intent.\n- Where code and a design page disagree, say both and cite both; do not silently pick one.\n- Cite a ticket only for work in flight or a known defect, never as evidence of how the system behaves.\n- Where the project's own docs and the code disagree, go by the code and say on the page that the doc is out of date.\n- Leave out what the code does not show. A gap is better than a confident guess."
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
