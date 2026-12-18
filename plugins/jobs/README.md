<!-- generated from docs/plugins/jobs.md.j2 by make docs; edit that file instead -->

# jobs

Buttons that run project commands on the server: tests, a build, a deploy check. They show on every ticket and on the plugin's page at `/jobs`, and `tkt jobs run` runs the same ones from the command line. Turning the plugin off removes them all. Needs jq[^jq].

Not to be confused with [services](../services/README.md), which keep long-running processes up; a job runs once and leaves a log. [kanban](../kanban/README.md), [wiki](../wiki/README.md) and [ui](../ui/README.md) show its actions in their menus.

<a id="diagrams"></a>

## Diagrams

```mermaid
---
title: An action, from config to a logged job
---
flowchart LR
  config["actions: .tkt/tkt.json, plugins' tkt.json"] --> button["button: ticket, page, menu"]
  config --> cli["tkt jobs run"]
  button -- "POST" --> web["jobs page (CGI)"]
  web -- "fork, setsid" --> sup["supervisor"]
  cli --> sup
  sup -- "runs cmd" --> job[".tkt/jobs/&lt;id&gt;: log, status"]
  job -- "followed by" --> log["job page"]
```

## CLI

- `tkt jobs list [-f default|json | --json]`

  Every action: name, label, icon, scope and command.

- `tkt jobs run <name> [target...]`

  Run one as its button does, streaming the job's log, and exit with its code.

- `tkt jobs clean [--keep <keep>]`

  Move old finished jobs to the temp dir.

A ticket action takes a ticket id, and a wiki or template action a wiki page; key=value pairs are a plugin action's context.

## Web UI

**Project Actions** in the menu opens `/jobs`, with a button per project action and the recent jobs; **New Action** opens its config form. An action with a `urn` shows in the submenu of each ticket, wiki page or tree path it matches. Each job has a page that follows its log. See [Serving](#serving) for what the pages need.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/actions-dark.png"><img src="../../docs/img/shots/actions-dark.png" width="390" alt="Project actions"></a><br><sub>Project actions</sub></td><td align="center"><a href="../../docs/img/shots/job-log.png"><img src="../../docs/img/shots/job-log.png" width="390" alt="Job log"></a><br><sub>Job log</sub></td></tr>
</table>

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:jobs
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                       | Summary                                                                                                    |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| GET    | `/jobs/`: `urn:tkt:job` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                     | The actions and the recent jobs; its json is the jobs the query asks for.                                  |
| GET    | `/jobs/actions/`: of kind `action` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>          |                                                                                                            |
| GET    | `/jobs/actions/<path:id>`: of kind `action` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | The actions as urns: the list and each one's json; the page of either is the Actions tab of the jobs page. |
| GET    | `/jobs/actions`                                                                                                                             | The list's address without its closing slash, sent on to the list with its query.                          |
| GET    | `/jobs/buttons`                                                                                                                             |                                                                                                            |
| POST   | `/jobs/run/<name>`                                                                                                                          |                                                                                                            |
| GET    | `/jobs/job/<path:job>`                                                                                                                      |                                                                                                            |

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

| Action       | Name            | Shows on | Runs    |
| ------------ | --------------- | -------- | ------- |
| Test Action  | `test-action`   |          | command |
| Clean Jobs   | `clean-jobs`    |          | command |
| Purge Closed | `tickets-clean` |          | command |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json): its menu entries, a `clean-jobs` action, and the pages its css and js load on.

```json
{
  "description": "Buttons and `tkt jobs` commands that run project actions or an agent, on the server, as logged jobs.",
  "grants": {
    "jobs/write": {
      "description": "write the files of the job a run is in",
      "capabilities": [
        {
          "files": ".tkt/jobs/$TKT_JOB",
          "write": true
        }
      ]
    }
  },
  "init": [
    "init"
  ],
  "kind": "job",
  "kinds": {
    "action": {
      "icon": "bolt"
    }
  },
  "routes": {
    "job": {
      "": "/ext/tkt/plugin/jobs/job/{id}",
      "topo": "/ext/tkt/plugin/jobs/job/{id}/topo"
    }
  },
  "shortcut": [
    {
      "key": "j",
      "url": "/jobs",
      "label": "jobs",
      "hint": "the project's actions and their jobs"
    }
  ],
  "menu": [
    {
      "label": "Jobs",
      "icon": "settings-bolt",
      "url": "/jobs",
      "group": "hub"
    },
    {
      "label": "New Action",
      "icon": "settings-plus",
      "url": "/jobs#config",
      "group": "new"
    },
    {
      "label": "Project Actions",
      "icon": "settings-bolt",
      "group": "core"
    }
  ],
  "actions": [
    {
      "name": "test-action",
      "label": "Test Action",
      "icon": "flask",
      "scope": "project",
      "shy": true,
      "command": "for i in 1 2 3 4 5; do echo \"test action: step $i\"; sleep 1; done"
    },
    {
      "name": "clean-jobs",
      "label": "Clean Jobs",
      "icon": "archive",
      "command": "tkt jobs clean --keep 0"
    },
    {
      "name": "tickets-clean",
      "label": "Purge Closed",
      "icon": "trash",
      "command": "tkt clean --force"
    }
  ],
  "skin": [
    {
      "pages": [
        "tktview"
      ],
      "css": [
        "actions.css"
      ],
      "js": [
        "ticket.js"
      ]
    },
    {
      "pages": [
        "wiki"
      ],
      "css": [
        "actions.css"
      ],
      "js": [
        "wiki.js"
      ]
    },
    {
      "pages": [
        "*"
      ],
      "css": [
        "menu.css"
      ],
      "js": [
        "script.js"
      ]
    }
  ]
}
```

Actions live under the `actions` key of `.tkt/tkt.json`, and of each enabled plugin's `tkt.json`. Layers merge nearer over farther, records matched by `name`, and `"enabled": false` drops an inherited one; see [Config layers](https://mattvonrocketstein.github.io/tkt/config/#layers) for the full rule. The tracker's actions come first, then each plugin's, and the first of a name wins.

```json
{
  "actions": [
    {"name": "test", "label": "Run tests", "icon": "player-play", "command": "make test"},
    {"name": "grep", "label": "Find mentions", "comment": true, "urn": "urn:tkt:ticket:*", "command": ["git", "grep", "-n", "{ticket}"]}
  ]
}
```

A `urn` pattern attaches an action to the tickets, wiki pages or tree paths it matches: its button shows on their pages, and `tkt jobs run` needs one. An action without one is a *project action*, shown on the jobs page.

```json
{"name": "template-page-echo", "urn": "urn:tkt:wiki:templates/*", "command": "echo page: {wiki_page}"}
{"name": "py-lint", "urn": "urn:tkt:src:fs::*.py", "command": "ruff check {src_path}"}
{"name": "urn-echo", "urn": ["urn:tkt:ticket:*", "urn:tkt:wiki:*"], "command": "echo {urn}"}
```

```bash
tkt jobs list
tkt jobs run test
tkt jobs run grep 1f3a9c
tkt jobs run template-page-echo templates/Style
tkt jobs run urn-echo 1f3a9c
tkt jobs run urn-echo urn:tkt:wiki:Home
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="domain-model"></a>

## Domain model

The detail behind the plugin contract's [actions](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-actions).

```mermaid
---
title: Domain model
---
flowchart TB
  action["Action"] -- does --> body["Body<br/>command, skill, prompt, script, rpc or each"]
  action -- attached by --> urn["Urn pattern"]
  urn -- matches --> resource["Resource<br/>ticket, wiki page, tree path"]
  action -- runs as --> job["Job"]
  body -- skill or prompt runs on --> agent["Agent"]
  body -- verdicts asked of --> classifier["Classifier"]
  body -- each runs per ticket --> action
```

| #   | Noun        | Is                                                           | Notes                                                              |
| --- | ----------- | ------------------------------------------------------------ | ------------------------------------------------------------------ |
| N1  | Action      | an entry under `actions`                                     | the tracker's, then each plugin's; the first of a name wins        |
| N2  | Body        | one of `command`, `skill`, `prompt`, `script`, `rpc`, `each` | what the action does                                               |
| N3  | Urn pattern | its `urn`                                                    | without one, it is a project or plugin action, by `scope`          |
| N4  | Resource    | a ticket, wiki page or tree path                             | where its button shows, and what `{ticket}` and the like fill from |
| N5  | Job         | a run in `.tkt/jobs/`                                        | command, log and exit code; once at a time per action and resource |
| N6  | Agent       | a harness [agent](../harness/README.md#domain-model)         | runs a `skill` or `prompt`; `agent` picks one by name              |
| N7  | Classifier  | a harness [classifier](../harness/README.md#domain-model)    | answers a body with `verdicts`                                     |

<a id="agent-actions"></a>

## Agent actions

`skill` hands the ticket to an agent: its words follow `/tkt {ticket}` to make a [tkt skill](https://mattvonrocketstein.github.io/tkt/#skill) prompt, which fills `{prompt}` in the top-level `agent` command. A skill action is skipped while no `agent` is set. `agent` may instead name an entry of `plugins.harness.agents`; only `cli` agents run as actions. Inside a job, `TKT_JOB` and `TKT_ACTION` are set, so the skill posts its result as a comment.

```json
{
  "agent": "claude -p {prompt} --permission-mode dontAsk --allowedTools 'Bash(tkt:*)' 'Bash(git status:*)' 'Bash(git diff:*)' 'Bash(git log:*)' 'Bash(git show:*)' Read Grep Glob",
  "actions": [
    {"name": "groom", "label": "Groom", "icon": "wand", "urn": "urn:tkt:ticket:*", "skill": ["groom"]},
    {"name": "review", "label": "Review", "icon": "eye-check", "urn": "urn:tkt:ticket:*", "skill": ["review"]}
  ]
}
```

## Jobs

Each run is a job in `.tkt/jobs/`, with its command, log and exit code. A button starts it in the background and opens its page, which follows the log. A job already running isn't started twice: once per project action, and once per ticket, page or path for an action with a urn. **Clean Jobs**, or `tkt jobs clean [--keep <n>]`, moves finished jobs to the temp dir rather than deleting them.

Actions run with the server user's `HOME`, and a `PATH` that starts with the running tkt, then `~/.local/bin`. Give anything else by full path.

<a id="serving"></a>

## Serving

Actions need the server that `tkt serve` starts. Under plain `fossil ui` there are no actions, and tickets show no buttons.

<a id="references"></a>

## References

[^jq]: [jqlang.org](https://jqlang.org)
