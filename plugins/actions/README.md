<!-- generated from docs/plugins/actions.md.j2 by make docs; edit that file instead -->
# actions


Buttons that run project commands on the server: tests, a build, a deploy check. They show on every ticket and on the plugin's page at `/ext/tkt/plugin/actions`, and `tkt actions run` runs the same ones from the command line. Turning the plugin off removes them all. Needs jq[^jq].


## CLI

| Command | Effect |
| --- | --- |
| `tkt actions list [-f default\|json \| --json]` | Every action: name, label, icon, scope and command. |
| `tkt actions run <name> [target...]` | Run one as its button does, streaming the job's log, and exit with its code. |
| `tkt actions clean [--keep <keep>]` | Move old finished jobs to the temp dir. |

A ticket action takes a ticket id, and a wiki or template action a wiki page; key=value pairs are a plugin action's context.

## Web UI

**Project Actions** in the menu opens `/ext/tkt/plugin/actions`, with a button per project action and the recent jobs; **New Action** opens its config form. Ticket actions show as buttons on every ticket page. Wiki actions show in an **Actions…** menu on wiki pages. Each job has a page that follows its log. See [Serving](#serving) for what the pages need.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/actions-light.png"><img src="../../docs/img/shots/actions-light.png" width="260" alt="Project actions"></a><br><sub>Project actions</sub></td><td align="center"><a href="../../docs/img/shots/actions-dark.png"><img src="../../docs/img/shots/actions-dark.png" width="260" alt="Project actions, dark"></a><br><sub>Project actions, dark</sub></td><td align="center"><a href="../../docs/img/shots/job-log.png"><img src="../../docs/img/shots/job-log.png" width="260" alt="Job log"></a><br><sub>Job log</sub></td></tr>
</table>

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json): its menu entries, a `clean-jobs` action, and the pages its css and js load on.

```json
{
  "menu": [
    {
      "label": "New Action",
      "icon": "settings-plus",
      "url": "/ext/tkt/plugin/actions#config",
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
      "name": "clean-jobs",
      "label": "Clean Jobs",
      "icon": "archive",
      "command": "tkt actions clean --keep 0"
    },
    {
      "name": "tickets-clean",
      "label": "Purge Closed",
      "icon": "trash",
      "command": "tkt clean --force"
    },
    {
      "name": "ticket-split",
      "label": "Split ticket",
      "icon": "arrows-split",
      "skill": [
        "this ticket is too big: split it into two logical parts with a clear order. This ticket keeps the first part: edit its description down to that part, and set its title to its old title followed by (part 1 of 2). File a new ticket for the second part, titled with the same old title followed by (part 2 of 2), with the same type, severity and tags. Every piece of information goes to one part or the other; drop nothing. Link the two without a common parent: make the new ticket blocked by this one, and start each description with a line naming the other part by its ticket link. If the ticket is not too big to split, say so and change nothing."
      ]
    },
    {
      "name": "ticket-clean",
      "label": "Clean up",
      "icon": "brush",
      "skill": [
        "this ticket's content needs tidying, not rethinking: reformat and restructure it, and keep every piece of information and detail. A title is a few words that name the problem or change: if this one runs past about 60 characters, or carries detail after a colon, a comma or in parentheses, shorten it, and move whatever the shorter title drops into the first lines of the description. Treat every section heading the same way: cut a long one down to a few words that name the section, drop parentheticals from it, and put what you cut into that section's first line. In the description, break long sections and run-on paragraphs into lists, give it clear section headings in a sensible order, group related points under one heading, and put commands, paths and code in fenced blocks or backticks. Do not add new claims, drop details, change the meaning, or touch the ticket's type, severity, status, tags or links. If the ticket is already tidy, say so and change nothing."
      ]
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
    {"name": "grep", "label": "Find mentions", "comment": true, "command": ["git", "grep", "-n", "{ticket}"]}
  ]
}
```

A command that uses `{ticket}` is a *ticket action*: its button shows only on tickets, and `tkt actions run` needs an id. Anything else is a *project action*, shown on the actions page and on every ticket; run from a ticket, it records that ticket and can comment there.

A command that uses `{wiki_page}` is a *wiki action*: it shows on wiki pages, and `tkt actions run` needs a page name. A *template action* is a wiki action with `"scope": "template"`, shown only on `templates/*` pages.

```bash
tkt actions list
tkt actions run test
tkt actions run grep 1f3a9c
```

<a id="schema"></a>
## Schema

This plugin does not have a config schema.


## Agent actions

`skill` hands the ticket to an agent: its words follow `/tkt {ticket}` to make a [tkt skill](https://mattvonrocketstein.github.io/tkt/#skill) prompt, which fills `{prompt}` in the top-level `agent` command. Skill actions are always ticket actions, and are skipped while no `agent` is set. `agent` may instead name an entry of `plugins.harness.agents`; only `cli` agents run as actions. Inside a job, `TKT_JOB` and `TKT_ACTION` are set, so the skill posts its result as a comment.

```json
{
  "agent": "claude -p {prompt} --permission-mode dontAsk --allowedTools 'Bash(tkt:*)' 'Bash(git status:*)' 'Bash(git diff:*)' 'Bash(git log:*)' 'Bash(git show:*)' Read Grep Glob",
  "actions": [
    {"name": "groom", "label": "Groom", "icon": "wand", "skill": ["groom"]},
    {"name": "review", "label": "Review", "icon": "eye-check", "skill": ["review"]}
  ]
}
```

## Jobs

Each run is a job in `.tkt/jobs/`, with its command, log and exit code. A button starts it in the background and opens its page, which follows the log. A job already running isn't started twice: once per project action, once per ticket for a ticket action, once per page for a wiki action. **Clean Jobs**, or `tkt actions clean [--keep <n>]`, moves finished jobs to the temp dir rather than deleting them.

Actions run with the server user's `HOME`, and a `PATH` that starts with the running tkt, then `~/.local/bin`. Give anything else by full path.

## Serving

Actions need the server that `tkt serve` starts. Under plain `fossil ui` there are no actions, and tickets show no buttons.

[^jq]: [jqlang.org](https://jqlang.org)


<a id="references"></a>
## References

