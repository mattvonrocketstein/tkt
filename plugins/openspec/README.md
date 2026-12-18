<!-- generated from docs/plugins/openspec.md.j2 by make docs; edit that file instead -->

# openspec

[OpenSpec](https://github.com/Fission-AI/OpenSpec) in docker over the tracker's `.tkt/openspec`: a ticket's proposal, design and tasks, each written by a model and put on the ticket as a comment.

Each ticket has one OpenSpec change, and each step writes one of its documents. The model gets OpenSpec's instructions and template for that document, with the ticket's text as the request. Needs docker[^docker].

## CLI

- `tkt spec propose [-n] <urn>`

  Write the ticket's proposal from its text, or a section's, into its change and comment it; -n prints the prompt and writes nothing

- `tkt spec design [-n] <urn>`

  Write the change's design.md, as propose does

- `tkt spec tasks [-n] <urn>`

  Write the change's tasks.md, as propose does; task is the same

- `tkt spec -- <openspec args>`

  Openspec with these arguments

- `tkt spec init [--build]`

  Build the image, then make .tkt/openspec from the config; --build only builds

A ticket is named by its id or its urn. A urn with a section uses that section's text as the request.

```bash
tkt spec propose 20435bb456
tkt spec design 'urn:tkt:ticket:20435bb456#scope'
tkt spec tasks -n 20435bb456
```

Anything after `--` goes to OpenSpec's own command line:

```bash
tkt spec -- list
tkt spec -- validate 20435bb456
```

## Web UI

**OpenSpec** in a ticket's submenu opens **Propose**, **Design** and **Tasks**. Each runs as a [job](../jobs/README.md), and its document lands on the ticket as a comment by `plugin:openspec`, set in two columns.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:openspec
```

<a id="data-api"></a>

## Data API

This plugin does not contribute a [Data API](https://mattvonrocketstein.github.io/tkt/api/).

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

| Action  | Name           | Shows on           | Runs    |
| ------- | -------------- | ------------------ | ------- |
| Propose | `spec-propose` | `urn:tkt:ticket:*` | command |
| Design  | `spec-design`  | `urn:tkt:ticket:*` | command |
| Tasks   | `spec-tasks`   | `urn:tkt:ticket:*` | command |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="base-container"></a>

## Base Container

| Image                    | Base                                            | Adds                                                     | Size   |
| ------------------------ | ----------------------------------------------- | -------------------------------------------------------- | ------ |
| `tkt-openspec/cli:2.3.0` | [node:22-alpine](https://hub.docker.com/_/node) | [OpenSpec](https://github.com/Fission-AI/OpenSpec) 2.3.0 | 256 MB |

Sizes are uncompressed, as built for arm64.

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json):

````json
{
  "description": "OpenSpec in docker over the tracker's .tkt/openspec: a ticket's proposal, written and put on it as a comment.",
  "cli_name": "spec",
  "authors": {
    "plugin:openspec": {
      "icon": "hexagon-letter-o"
    }
  },
  "init": [
    "init",
    "build"
  ],
  "actions": [
    {
      "name": "spec-propose",
      "shy": true,
      "label": "Propose",
      "icon": "bulb",
      "urn": "urn:tkt:ticket:*",
      "command": "tkt spec propose \"$TKT_URN\""
    },
    {
      "name": "spec-design",
      "shy": true,
      "label": "Design",
      "icon": "ruler-2",
      "urn": "urn:tkt:ticket:*",
      "command": "tkt spec design \"$TKT_URN\""
    },
    {
      "name": "spec-tasks",
      "shy": true,
      "label": "Tasks",
      "icon": "list-check",
      "urn": "urn:tkt:ticket:*",
      "command": "tkt spec tasks \"$TKT_URN\""
    }
  ],
  "urn_actions": [
    {
      "name": "openspec",
      "label": "OpenSpec",
      "hint": "Propose, design or task out a spec for this",
      "icon": "hexagon-letter-o",
      "ui": {
        "extends": "openspec.openspec",
        "jobs": [
          "spec-propose",
          "spec-design",
          "spec-tasks"
        ]
      },
      "urn": [
        "urn:tkt:ticket:*"
      ],
      "tags": [
        "openspec",
        "submenu"
      ]
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "openspec.js"
      ]
    },
    {
      "pages": [
        "tktview"
      ],
      "css": [
        "openspec.css"
      ]
    }
  ],
  "requires": {
    "tools": [
      "docker"
    ],
    "assert": [
      "docker compose version"
    ]
  },
  "version": "2.3.0",
  "model": "spec-reader",
  "classifiers": {
    "spec-reader": {
      "backend": "cli",
      "model": "sonnet",
      "cmd": "claude -p {prompt} --model {model} --tools 'Read,Grep,Glob' --allowedTools Read Grep Glob --permission-mode dontAsk --strict-mcp-config --no-chrome --setting-sources '' --no-session-persistence --json-schema {schema} --output-format json",
      "filter": "input | .structured_output | tojson"
    }
  },
  "schema": "spec-driven",
  "context": "",
  "rules": {},
  "templates": {
    "proposal.md": "## Why\n\n<!-- Explain the motivation for this change. What problem does this solve? Why now? -->\n\n## What Changes\n\n<!-- Describe what will change. Be specific about new capabilities, modifications, or removals. -->\n\n## Capabilities\n\n### New Capabilities\n<!-- Capabilities being introduced. Name each capability for a cohesive system\n     behavior that can own related requirements as the system evolves. Do not name\n     implementation tasks or proposal sections. Avoid broad catch-all names. Use\n     kebab-case for path segments you introduce (e.g., user-auth or identity/user-auth)\n     that follow the project's existing spec organization. Each creates\n     specs/<capability-path>/spec.md. -->\n- `<capability-path>`: <brief description of what this capability covers>\n\n### Modified Capabilities\n<!-- Existing capabilities whose REQUIREMENTS are changing (not just implementation).\n     Only list here if spec-level behavior changes. Each needs a delta spec file.\n     Use the exact existing path under openspec/specs/. Leave empty if no requirement\n     changes. A change with no capabilities at all (pure refactor, tooling, docs)\n     must set `skip_specs: true` in its .openspec.yaml - openspec validate rejects\n     a zero-delta change without that marker. Do not invent a requirement just to\n     satisfy validation. -->\n- `<existing-capability-path>`: <what requirement is changing>\n\n## Impact\n\n<!-- Affected code, APIs, dependencies, systems -->\n",
    "design.md": "## Context\n\n<!-- Current state and constraints that shape the approach. See proposal.md for motivation - don't restate it -->\n\n## Goals / Non-Goals\n\n**Goals:**\n<!-- What this design aims to achieve -->\n\n**Non-Goals:**\n<!-- What is explicitly out of scope -->\n\n## Decisions\n\n<!-- Key design decisions with rationale and alternatives considered -->\n\n## Risks / Trade-offs\n\n<!-- Known risks and trade-offs -->\n",
    "tasks.md": "## 1. <!-- Task Group Name -->\n\n- [ ] 1.1 <!-- Task description -->\n- [ ] 1.2 <!-- Task description -->\n\n## 2. <!-- Task Group Name -->\n\n- [ ] 2.1 <!-- Task description -->\n- [ ] 2.2 <!-- Task description -->\n"
  },
  "openspec_schema": {
    "artifacts": [
      {
        "id": "tasks",
        "instruction": "Create the task list that breaks down the implementation work.\n\nBefore writing tasks, check design.md for Open Questions. If any of them\nwould change what gets built, resolve them with the user first - do not\nbake an unstated assumption into the task list.\n\n**IMPORTANT: Follow the template below for tracked tasks.** The apply phase parses\ncheckbox format to track progress. A box holding only `x` counts as done,\nupper or lower case and with any spacing, so `- [ x]` is done too. Every\nother marker, including `- [~]`, `- [-]` and an empty `- []`, reads as\nunfinished. A line with no checkbox is not tracked at all.\n\nGuidelines:\n- Group related tracked tasks under ## numbered headings\n- Each tracked task MUST be a checkbox: `- [ ] X.Y Task description`\n- Tasks should be small enough to complete in one session\n- Order tasks by dependency (what must be done first?)\n- Track implementation and verification work that can be completed before\n  archive. If the requested workflow includes archive or work that requires\n  this change to be archived, preserve those steps as plain bullets in an\n  optional `## Workflow follow-up` section at the end of tasks.md. These\n  bullets are reference information outside tracked task progress.\n- Each task MUST state how to verify completion (a test, command,\n  observable behavior, or delivered artifact). Put the verification in\n  that task's checkbox description. Use a separate verification task only\n  when it checks broader integration or system behavior that spans\n  multiple implementation tasks.\n- Each task group MUST land the tests and documentation its own work\n  calls for. Do NOT collect testing or documentation into a final group -\n  when a late group first exercises work from an early one, the failures\n  cascade back through every group in between and force rework. A group\n  whose work calls for neither, such as scaffolding or dependency setup,\n  carries neither. A final group is for integration checks only, not for\n  the tests and docs an earlier group owed.\n\nExample:\n```\n## 1. Setup\n\n- [ ] 1.1 Create new module structure and verify expected files are present\n- [ ] 1.2 Add dependencies to package.json and verify package installation succeeds\n\n## 2. Core Implementation\n\n- [ ] 2.1 Implement data export function and verify the export test passes\n- [ ] 2.2 Add CSV formatting utilities and verify unit tests cover quoting and delimiters\n- [ ] 2.3 Document the export API in docs/export.md and verify the documented command runs as written\n```\n\nWhen applicable, append workflow follow-up as plain bullets, for example:\n```\n## Workflow follow-up\n\n- Archive the change after the project's review requirements are satisfied.\n- Verify the archived result.\n```\n\nReference specs for what needs to be built, design for how to build it.\n"
      }
    ]
  },
  "change": "{id}",
  "create": [
    "new",
    "change",
    "{change}",
    "--description",
    "{title}",
    "--schema",
    "{schema}",
    "--json"
  ],
  "instructions": [
    "instructions",
    "{artifact}",
    "--change",
    "{change}",
    "--schema",
    "{schema}",
    "--json"
  ]
}
````

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="changes"></a>

## Changes

A ticket's change is a folder named by `change`, the ticket's id by default. Each step writes one file in it, and a later step reads the earlier ones.

```text
.tkt/openspec/changes/<id>/proposal.md
.tkt/openspec/changes/<id>/design.md
.tkt/openspec/changes/<id>/tasks.md
```

<a id="customizing"></a>

## Customizing

`.tkt/openspec`'s own config is made again from `plugins.openspec` on every call, so the project's `.tkt/tkt.json` is the place to change it.

```json
{
  "plugins": {
    "openspec": {
      "context": "Python 3.12 and pytest. Plugins live under plugins/.",
      "rules": {"tasks": ["Every task names the test that proves it."]}
    }
  }
}
```

| Key               | Sets                                                                   |
| ----------------- | ---------------------------------------------------------------------- |
| `version`         | the OpenSpec release the image is built with                           |
| `model`           | the [classifier](../harness/README.md) that writes each document       |
| `schema`          | the OpenSpec schema the documents follow                               |
| `context`         | project background given with every document                           |
| `rules`           | extra rules, by document                                               |
| `templates`       | each document's template, by file name                                 |
| `openspec_schema` | changes laid over the schema itself, such as a document's instructions |
| `change`          | the change's name, from the ticket's `{id}`, `{title}` or `{section}`  |

<a id="references"></a>

## References

[^docker]: [Docker](https://docs.docker.com/get-docker/), with the compose plugin
