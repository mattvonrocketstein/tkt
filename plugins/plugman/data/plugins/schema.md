# tkt.json

The format of tkt's config files. This page is kept by the **plugman** plugin and rewritten by `tkt init`, so edit
`plugins/plugman/data/plugins/schema.md` in tkt rather than this page.

## Where config comes from

Config is read from several `tkt.json` files, farthest first, and merged:

1. The omnibus build's own, `/zip/tkt.json`; only the omnibus has it.
2. A `tkt.json` at the top of each folder of plugins.
3. Each plugin's own `tkt.json`, which speaks for `plugins.<name>`; the **actions** plugin's gives one action,
   **Clean Jobs**.
4. The tracker's own, `.tkt/tkt.json` beside `.tkt.fossil`. `tkt init` writes an empty one when there is none,
   and never touches one that exists.

Nearer layers win. Objects merge key by key; a list of records, such as `actions` or a plugin's `menu`, keeps the
farther list's order, a nearer record with the same `name` (or `label`, when it has no name) replaces that record,
and other nearer records go last. Anything else is replaced whole. A record with `"enabled": false` is dropped
after the merge, so `"plugins": {"jobs": {"actions": [{"name": "clean-jobs", "enabled": false}]}}` removes the
inherited action.

These files are plain json: comments are not allowed, and a file that does not parse is ignored with a note.

## actions

Buttons in the web ui that run commands on the server, on the **actions** plugin's page and on each ticket.
`tkt jobs list` shows them and `tkt jobs run <name> [<id>]` runs one from the command line. They need jq and
the actions plugin; with it turned off there are none. The tracker's own come first, then each enabled plugin's,
and where two share a name the first wins.

| Key | Meaning |
| --- | --- |
| `name` | Lowercase letters, digits and dashes; part of the url. |
| `label` | The button text; defaults to the name. |
| `command` | Run from the tracker's directory. A string is a line of bash, so pipes and `&&` work; a list is the argv, run without a shell, so an argument may hold spaces. `{ticket}` becomes the ticket id, `{repo}` the tracker's path, and `{tkt}` tkt's own path; in a string each becomes a quoted variable (`$TKT_TICKET`, `$TKT_DB`, `$TKT_BIN`), never pasted into the code. Plain `tkt` is the same tkt too, since a job's `PATH` starts with it. |
| `comment` | Optional; `true` posts the exit code and the last 40 lines of output to the ticket the run started from. |
| `icon` | Optional; a tabler icon name, as [tabler.io/icons](https://tabler.io/icons) shows them, such as `player-play`. It loads from the cdn, so offline the button shows its label alone. |
| `skill` | Instead of `command`: the words of a tkt skill instruction, run by the agent on the ticket. `["groom"]` makes the prompt `/tkt {ticket} groom`, which fills `{prompt}` in the agent's argv. A skill action is always a ticket action, and is skipped while there is no agent. |

A command that uses `{ticket}` makes a **ticket action**: its button shows only on ticket pages, and it runs once at
a time per ticket. Any other is a **project action**: its button shows everywhere, and run from a ticket, that
ticket only says where a comment goes.

Every run is a job, kept in `.tkt/jobs/` with its command, log and exit code. Clean Jobs retires every finished one
to `${TMPDIR:-/tmp}/tkt-jobs/`, where nothing is deleted; `--keep <n>` would spare the newest n.

Examples:

```json
{"name": "test", "label": "Run tests", "icon": "player-play", "comment": true, "command": "make test"}
{"name": "clean-tickets", "label": "Purge Closed", "icon": "trash", "command": "tkt clean --force"}
{"name": "grep", "label": "Find mentions", "comment": true, "command": ["git", "grep", "-n", "{ticket}"]}
{"name": "groom", "label": "Groom", "icon": "wand", "skill": ["groom"]}
{"name": "review", "label": "Review", "icon": "eye-check", "skill": ["review"]}
```

## agent

The coding agent, set once for every skill action, with a `{prompt}`: like a command, a line of bash or a list of
arguments. In a line of bash the prompt is filled in already quoted. tkt is not tied to one agent; this is Claude
Code, headless, with the tracker and read-only tools:

```json
"agent": "claude -p {prompt} --permission-mode dontAsk --allowedTools 'Bash(tkt:*)' 'Bash(git status:*)' 'Bash(git diff:*)' 'Bash(git log:*)' 'Bash(git show:*)' Read Grep Glob"
```

## plugins.&lt;name&gt;

What a plugin adds. A plugin's own `tkt.json` holds just this part, without the `plugins.<name>` wrapper.

The machine-readable form of this page is `tkt.schema.json` beside the plugman plugin's `tkt.json`: a tracker's file
matches the schema itself, and a plugin's own file matches its `#/$defs/plugin`.

### enabled

`true` or `false`; whether the plugin is in use on this tracker. It defaults to `true`, and a tracker turns an
installed plugin off with `"plugins": {"<name>": {"enabled": false}}`. For now this only records the choice:
`tkt plugins` and the plugins page show it, but tkt still loads the plugin.

### cli_name

The word after `tkt` that runs the plugin's command, when it should differ from the folder name: the **plugman**
plugin sets `"cli_name": "plugins"`, so `tkt plugins list` runs it. The folder name works too.

### menu

Main menu entries, drawn as icon buttons in a section of the plugin's own.

| Key | Meaning |
| --- | --- |
| `label` | The entry's name; shown as text when there is no icon. |
| `icon` | A tabler icon name, drawn in the link color from the plugin's `web/icons/`; `tkt init` fetches a missing one. |
| `tooltip` | The hover text; defaults to the label. |
| `url` | Where it goes; defaults to the plugin's own page. A url starting with `/` is under the tracker's root. |
| `cap` | Fossil capability letters; any one of them shows the entry. Without it the entry always shows. |
| `group` | Optional; entries sharing a group, from any plugin, go under one dropdown button once there are two of them. `new` is the group of New Ticket, shown with a new-section icon left of Plugins. |

### actions

Actions as above, offered by the plugin.

### statuses, subsystems, types, priorities, severities, resolutions

Choices the plugin adds to a ticket field's form: `statuses` for status, `subsystems` for subsystem, and so on.
`tkt init` puts any that are missing at the top of the field's choices in `ticket-common`. The tracker's own
`tkt.json` can list the same keys at its top level. A nearer layer's list replaces a farther one's, but taking a
name out of the config leaves it on the form, since tickets may still have it.

```json
{"plugins": {"planner": {"statuses": ["Backlog", "Elaboration", "Grooming"]}}, "subsystems": ["api", "docs"]}
```

### skin

Stylesheets and scripts the plugin adds to fossil's built-in pages, such as `/chat`, which have no other way to load
them. A plugin's own pages, under `/ext`, link their files themselves and need no entry here.

| Key | Meaning |
| --- | --- |
| `pages` | Required. Fossil page names, such as `chat`, or `*` for every page. `ext` is refused, since that is where plugins' own pages live. An entry without pages adds nothing. |
| `css` | Paths under the plugin's `web/` folder. |
| `js` | Paths under the plugin's `web/` folder, loaded deferred. |
