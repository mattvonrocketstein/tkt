<!-- generated from docs/plugins/project.md.j2 by make docs; edit that file instead -->

# project

The project as a whole: its actions, its Makefile's targets and its tools, on one page.

Its main view is a [dboard](../dboard/README.md) dashboard, and its actions run as [jobs](../jobs/README.md). The Makefile's targets need the amk platform, which only the omnibus tkt runs on.

## CLI

This plugin does not contribute a CLI.

## Web UI

**Project** in the menu, or the `p` shortcut, opens `/project`: a dashboard of the favorite targets, the project's own actions and its tools. `/project/tabs` has the same in full, a tab each; **Automation** opens it on the Makefile's targets.

`/project/makefiles` lists the targets, as json with `format=json`, and only the favorites with `filter=favorite`. The `make` action runs a target as a job.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:project
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                     | Summary                                                                                                                      |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------- |
| GET    | `/project/`: `urn:tkt:plugin:project` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>     | The project as a whole, as a dboard: its json is the board from the plugin's config, which the dboard plugin's script draws. |
| GET    | `/project/tabs`: `urn:tkt:plugin:project` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | The project's content in full: one card, a tab each for its own actions, its Makefile's targets and its tools.               |
| GET    | `/makefiles/` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                             |                                                                                                                              |
| POST   | `/makefiles/favorite`                                                                                                                     | A target marked favorite or not; refused unless it comes from a page on this server.                                         |

<a id="prompts"></a>

## Prompts

Its [prompts](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-prompts):

| Prompt         | File                                                           |
| -------------- | -------------------------------------------------------------- |
| release-review | [prompts/release-review.prompt](prompts/release-review.prompt) |
| tests          | [prompts/tests.md](prompts/tests.md)                           |

<a id="roles"></a>

## Roles

Its [roles](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-roles):

| Role               | File                                                         |
| ------------------ | ------------------------------------------------------------ |
| API Reviewer       | [roles/reviewers/api.md](roles/reviewers/api.md)             |
| Factoring Reviewer | [roles/reviewers/factoring.md](roles/reviewers/factoring.md) |
| MVC Reviewer       | [roles/reviewers/mvc.md](roles/reviewers/mvc.md)             |
| Project SecOps     | [roles/reviewers/secops.md](roles/reviewers/secops.md)       |

<a id="tools"></a>

## Tools

| Tool             | Effect                                                                                                                          |
| ---------------- | ------------------------------------------------------------------------------------------------------------------------------- |
| `release_review` | A release candidate checked for leaked files, broken CI, bad doc links and loose ends, its failures filed as one review ticket. |

<a id="actions"></a>

## Actions

Its [actions](https://mattvonrocketstein.github.io/tkt/actions/):

| Action | Name   | Shows on | Runs    |
| ------ | ------ | -------- | ------- |
| make   | `make` |          | command |

<a id="mcp"></a>

## MCP

This plugin does not contribute [MCP servers](https://mattvonrocketstein.github.io/tkt/plugins/mcp/#contributions).

<a id="config"></a>

## Config

<details><summary>Config</summary>

The plugin's defaults, from [tkt.json](tkt.json): its menu, its shortcut and the dashboard's board.

```json
{
  "description": "The project as a whole: its automation and other views.",
  "grants": {
    "project/read": {
      "description": "read the project's files, read-only",
      "instructions": "The project's files are yours to read: list, find and search them, and read what matters. Cite a file by its path, with its lines when they matter.",
      "capabilities": [
        {
          "files": "."
        }
      ]
    },
    "project/write": {
      "description": "write the project's files",
      "instructions": "The project's files are yours to change: edit and write them as the request needs, and change nothing else.",
      "capabilities": [
        {
          "files": ".",
          "write": true
        }
      ]
    },
    "project/automation": {
      "description": "run the project's make targets, and no other command",
      "instructions": "The project's make targets are yours to run: its build, checks and tests. Run make with a target and nothing else on the line; no other command is allowed, and neither is a pipe, a redirect or a second command.",
      "capabilities": [
        {
          "commands": [
            "make"
          ]
        }
      ]
    },
    "project/shell": {
      "description": "run any command in the project; git only to read",
      "instructions": "Any command may be run in the project, its make targets included. Git may only be read: status, diff, log, show, ls-files, check-ignore and the like, run from the project folder without -C or -c. Leave commits and every other change to the repository to a human, and run each git command on its own, since a command line holding a refused one is refused whole.",
      "capabilities": [
        {
          "commands": [
            "*",
            "!git -C",
            "!git -c",
            "!git add",
            "!git am",
            "!git apply",
            "!git branch",
            "!git checkout",
            "!git cherry-pick",
            "!git clean",
            "!git clone",
            "!git commit",
            "!git config",
            "!git fetch",
            "!git filter-branch",
            "!git gc",
            "!git init",
            "!git merge",
            "!git mv",
            "!git notes",
            "!git pull",
            "!git push",
            "!git rebase",
            "!git replace",
            "!git reset",
            "!git restore",
            "!git revert",
            "!git rm",
            "!git stash",
            "!git submodule",
            "!git switch",
            "!git tag",
            "!git update-index",
            "!git update-ref",
            "!git worktree"
          ]
        }
      ]
    }
  },
  "init": [
    "init"
  ],
  "shortcut": [
    {
      "key": "p",
      "url": "/project",
      "label": "project",
      "hint": "the project as a whole: its actions, Makefile and tools"
    }
  ],
  "menu": [
    {
      "label": "Project",
      "icon": "stack-2",
      "group": "project"
    },
    {
      "label": "Automation",
      "url": "/project/tabs#makefile",
      "icon": "settings-automation",
      "group": "project"
    }
  ],
  "board": {
    "label": "Project",
    "grid": {
      "columns": 3,
      "areas": [
        "targets actions tools"
      ]
    },
    "containers": [
      {
        "type": "targets",
        "label": "Favorite Targets",
        "area": "targets",
        "src": "/ext/tkt/plugin/project/makefiles?filter=favorite&format=json",
        "href": "/project/tabs#makefile"
      },
      {
        "type": "actions",
        "label": "Actions",
        "area": "actions",
        "src": "/ext/tkt/plugin/jobs/actions/?format=json",
        "origin": "project config",
        "href": "/project/tabs#actions"
      },
      {
        "type": "tools",
        "label": "Tools",
        "area": "tools",
        "urn": "urn:tkt:plugin:project",
        "href": "/project/tabs#tools"
      }
    ]
  }
}
```

The favorite targets are the project's own config, kept in the tracker's `fx_project_config` table and not in any `tkt.json`. `tkt init` makes the table.

```sql
select json_extract(config, '$.makefiles.favorites') from fx_project_config where id = 1;
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
