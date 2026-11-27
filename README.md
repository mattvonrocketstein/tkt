<!-- header # tkt "tkt" | Basic Example #basic-example | Why https://mattvonrocketstein.github.io/tkt/but-why/ | Install #install | Config https://mattvonrocketstein.github.io/tkt/config/ | Usage #usage | Web UI #web-ui | Agents #agents | References #references | Dev https://mattvonrocketstein.github.io/tkt/dev/ -->

<h1><a id="tkt"></a>tkt<a href="https://mattvonrocketstein.github.io/tkt/dev/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.8.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.8.svg" alt="Dev"></picture></a><a href="#references"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.7.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.7.svg" alt="References"></picture></a><a href="#agents"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.6.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.6.svg" alt="Agents"></picture></a><a href="#web-ui"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.5.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.5.svg" alt="Web UI"></picture></a><a href="#usage"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.4.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.4.svg" alt="Usage"></picture></a><a href="https://mattvonrocketstein.github.io/tkt/config/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.3.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.3.svg" alt="Config"></picture></a><a href="#install"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.2.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.2.svg" alt="Install"></picture></a><a href="https://mattvonrocketstein.github.io/tkt/but-why/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.1.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.1.svg" alt="Why"></picture></a><a href="#basic-example"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.tkt.0.dark.svg"><img align=right src="docs/img/hdr/readme.tkt.0.svg" alt="Basic Example"></picture></a><br clear="all"></h1>
<!-- /header -->

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icon-dark.svg"><img src="docs/img/icon.svg" width="30%" alt="tkt"></picture></p>

<strong>tkt</strong> is an alternative front-end to fossil[^fossil], and optionally, an [alternate *distribution mechanism*](https://mattvonrocketstein.github.io/tkt/distro/) for fossil and fossil extensions.  It's opinionated, preconfigured, and mainly seeking to optimize for project management *(bug-tracking, project-docs, and project-actions)* and coordination *(forums, chat)* in a way that is **simple, local-first, and friendly for agents as well as humans**.  

In case you're not familiar with upstream, the basic features we're building on are:

* Single-file tool, 
* No-frills SQL under the hood
* Simple CLI / a Web UI / markdown support
* Full distributed version control, forums, chat, wiki, .. 

Unlike the upstream, `tkt` is less focused on version-control (you're probably using git). Fossil *does* ship with capabilities for project management, coordination, and extensions.. but by default it's somewhat unstructured and second-class.  Fossil isn't buggy, but the default workflow model and UX are [kind of weird](https://mattvonrocketstein.github.io/tkt/but-why/), and more like a framework than a solution.  Fossil is however *very flexible*, with a sophisticated and expressive backend.. so with the right glue it's more than capable of presenting a very different kind of model.  

Some of the improvements/extensions that `tkt` adds:

* Tickets get a concept of tagging and subtickets,
* Syntax-highlighting in markdown code-fences,
* Tickets and wiki support mermaid diagrams
* [Simplified CLI](#basic-example)
* Related [skills for Claude / pi](#skills)
* A [plugin system](plugins/)

<a id="basic-example"></a>

## Basic Example

See [Usage](#usage) for more, but you get the idea:  Ideal for ultralight in-repo or offline usage by human(s). Also ideal for [agents](#agents), who are already bash / SQL natives anyway. 

```bash
# CLI
tkt init
cat repro.md | tkt new title='widget explodes' tags='compiler oop'
tkt list
tkt show 896eb890

# Query by recents, or severity
tkt todo 5
tkt triage 5

# Read-only SQL
echo "select status, count(*) as n from ticket group by status;" | tkt sql

# Optional Web UI
tkt serve
```

This is about as simple as it gets.  One tool, many workflows, no hassle with auth or APIs.  Track the DB to share tickets with other devs.  Ignore the DB for a private local, no clutter on jira/github issues.  You can even use it *per task* for complex work that needs more structure than a TODO list.. and then just throw away the tracker when you're done.

<a id="install"></a>
## Install

You need fossil and bash, available in any package manager.  Then just put `tkt` somewhere on your path.

```bash
# Download it, make executable.
curl -fsSL -o ~/.local/bin/tkt \
  https://raw.githubusercontent.com/mattvonrocketstein/tkt/main/tkt
chmod +x ~/.local/bin/tkt

# Or, from a clone of this repo
make install.slim
```

The omnibus is the other way to install: one file with fossil, jq and bash inside, for a host that has none of them.  It is built from a clone, with amk[^amk] on your path.  `make install` builds it first, redoing only what is out of date; `make clean build` rebuilds it from a clean tree.

```bash
make install
```

<a id="config"></a>
Where the tracker lives, the environment variables, and adopting an existing fossil repository are covered on the [Config](https://mattvonrocketstein.github.io/tkt/config/) page.

<!-- header usage "Usage" | Tour #tour | CLI #cli | Fields #fields | Descriptions #descriptions | Cross-Refs #xrefs | SQL #sql | Output #output | Limits #limits -->

<h2><a id="usage"></a>Usage<a href="#limits"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.7.dark.svg"><img align=right src="docs/img/hdr/readme.usage.7.svg" alt="Limits"></picture></a><a href="#output"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.6.dark.svg"><img align=right src="docs/img/hdr/readme.usage.6.svg" alt="Output"></picture></a><a href="#sql"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.5.dark.svg"><img align=right src="docs/img/hdr/readme.usage.5.svg" alt="SQL"></picture></a><a href="#xrefs"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.4.dark.svg"><img align=right src="docs/img/hdr/readme.usage.4.svg" alt="Cross-Refs"></picture></a><a href="#descriptions"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.3.dark.svg"><img align=right src="docs/img/hdr/readme.usage.3.svg" alt="Descriptions"></picture></a><a href="#fields"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.2.dark.svg"><img align=right src="docs/img/hdr/readme.usage.2.svg" alt="Fields"></picture></a><a href="#cli"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.1.dark.svg"><img align=right src="docs/img/hdr/readme.usage.1.svg" alt="CLI"></picture></a><a href="#tour"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.usage.0.dark.svg"><img align=right src="docs/img/hdr/readme.usage.0.svg" alt="Tour"></picture></a><br clear="all"></h2>
<!-- /header -->

<a id="tour"></a>
### Quick Tour

```bash
# file one, with tags
cat repro.md | tkt new title='widget explodes' tags='compiler oop'

# correct the statement of the problem, leaving the discussion alone
cat rewritten.md | tkt edit 896eb890

# add to the discussion
printf 'Reproduced on 4.4.1 as well, see [a39d7663e6].\n' | tkt comment 896eb890

# find it again
tkt search widget
tkt list tag=compiler

# newest open tickets, or only the most severe ones
tkt todo
tkt triage -f json

# change one field
tkt set 896eb890 severity Critical

# close it
printf 'Fixed in abc1234, pinned by test_widget.\n' | tkt close 896eb890

# everything else.. just use sql.
tkt sql --schema
tkt sql "select substr(tkt_uuid,1,10) as id, title from ticket where status = 'Open';"
```

For the browser, see [Web UI](#web-ui).

<a id="cli"></a>
### CLI

**Setup**

| Verb | Purpose |
| --- | --- |
| `tkt init [--adopt] [--demo]` | Create the tracker and install its schema and view page; idempotent. `--demo` also adds each plugin's demo content, again on every run |
| `tkt skill [install [--project]]` | Print or install the [Claude Code Skill](#skill) |

**Reading tickets**

| Verb | Purpose |
| --- | --- |
| `tkt show <id>` | One ticket as markdown: title, fields, description, comments, cross-references |
| `tkt list [-f json] [status=...] [tag=...]` | One row per ticket; Open and WIP by default, `status=all` for everything |
| `tkt search <text>` | Case-insensitive substring across titles, descriptions, and comments |
| `tkt todo [N] [--triage] [-f FMT]` | The N newest open tickets, 10 by default, as id, title, severity, subsystem |
| `tkt triage [N] [-f FMT]` | Same as `todo --triage`: only the top severity present among open tickets |

For `todo` and `triage`, FMT is `txt`, `md`, or `json`.

**Writing tickets**

| Verb | Purpose |
| --- | --- |
| `tkt new title=... [field=value...]` | File a ticket; stdin becomes the markdown description |
| `tkt edit <id>` | Replace the description from stdin or `$EDITOR` |
| `tkt comment <id>` | Add a comment from stdin or `$EDITOR` |
| `tkt tag <id> <tag...>` | Replace the tag set; `--clear` empties it |
| `tkt block <id> <id...>` | Replace what the ticket waits on; `--clear` empties it |
| `tkt parent <id> <id>` | Make the ticket a subtask of another; `--clear` removes it |
| `tkt set <id> <field> [value...]` | Write one other field; the value comes from arguments or stdin |
| `tkt close <id> [resolution=...]` | Close the ticket; stdin is the closing comment; resolution defaults to `Fixed` |
| `tkt clean [--force]` | Purge closed tickets after listing them and asking; `--force` skips the prompt |

Undo a `tkt clean` with `tkt run purge undo <id>`.

**SQL**

| Verb | Purpose |
| --- | --- |
| `tkt sql <query>` | Read-only sql over the tracker, printed as a markdown table; the query can also come on stdin |
| `tkt sql --schema` | The ticket tables, their conventions, and example queries |

**Web server**

| Verb | Purpose |
| --- | --- |
| `tkt serve [port=...]` | The web ui, in the foreground, replacing any server this tracker already has |
| `tkt start [port=...]` | The same web ui, left running in the background; prints its url and returns |
| `tkt stop` | Stop the tracker's server, from any terminal; `--service <name>` stops only that managed service |
| `tkt status` | Print the server's url, or fail when none is running |

**Wiki**

| Verb | Purpose |
| --- | --- |
| `tkt wiki list [-f json] [prefix]` | One row per page, optionally only those under `prefix/`; alias `ls` |
| `tkt wiki show <page>` | A page's markdown on stdout, its version on stderr; alias `get` |
| `tkt wiki put <page> [--base <v>]` | Create or replace a page from stdin, always as markdown; unchanged text is skipped |
| `tkt wiki rm <page> [--base <v>]` | Retire a page; fossil keeps its history |
| `tkt wiki copy <template> <new-page>` | Start a page from a `templates/` page; another source needs `--force`; alias `cp` |

For `put`, `--base` refuses if the page changed since that version.

**Actions**

| Verb | Purpose |
| --- | --- |
| `tkt actions list [-f json]` | The [project actions](https://mattvonrocketstein.github.io/tkt/plugins/actions/), from `.tkt/tkt.json` and the plugins; needs jq |
| `tkt actions run <name> [<id>]` | Run one as its web button does, streaming its log; exits with its code |
| `tkt actions clean [--keep <n>]` | Retire all but the newest `n` finished jobs, 20 by default, to `$TMPDIR/tkt-jobs/` |

**Anything else**

| Verb | Purpose |
| --- | --- |
| `tkt run <fossil args...>` | Any fossil command against the tracker |

<a id="fields"></a>
### Fields and IDs

The `new` verb takes these fields: `title` (required), `type`, `status`, `severity`, `priority`, `subsystem`, `tags`, and `foundin`, which defaults to the current commit. A misspelled field fails instead of being dropped:

```text
$ tkt new title=x subsytem=core
tkt: unknown field: subsytem (known: title type status severity priority subsystem tags foundin)
```

`tkt init` offers `automation`, `tests`, `docs`, `cli`, `devx`, `ux`, and `ui` as subsystems in the web ui. Change the list under Admin > Tickets > Common; a later `tkt init` keeps your version.

Any unique uuid prefix works as an `<id>`. An ambiguous or unknown prefix fails.

<a id="descriptions"></a>
### Text fields

Fossil appends to a ticket field only when its name carries a leading plus. The schema `tkt` installs adds four ordinary fields: `description`, `tags`, `blockers`, and `parent`. Setting any of them replaces the old value, while `icomment` stays the append-only comment log.

That split is the whole design. A ticket reads as one current statement of the problem, with the discussion beside it. **No verb except `run` shuns an artifact or rebuilds history**, so earlier versions of a description stay reachable:

```bash
tkt run ticket history 896eb890
```

Descriptions and comments are markdown, and the web view renders them as markdown, so tables, fenced code, and links all work.

> **Screenshots:** pikchr and mermaid diagrams rendered in a ticket are in the [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/#diagrams).

<a id="xrefs"></a>
### Cross-References

There are two kinds, stored differently.

**Blockers** are a declared relation, held in the `blockers` field as canonical ten-char ids. Only the waits-on direction is stored. `tkt show` derives what a ticket blocks by asking which tickets list it, so the two views cannot disagree. Ids resolve when they are written, so a typo fails immediately instead of leaving a dead reference.

```bash
tkt block 896eb890 a39d7663e6 0991582b19
tkt block 896eb890 --clear
```

**Subtasks** are one level deep, held in the `parent` field as a single ten-char id. A parent cannot have a parent, and a ticket with subtasks cannot become one, so there are no cycles or trees to reason about. `tkt show` lists a ticket's `Parent` or its `Subtasks`, and the subtasks of one parent are its siblings. A parent with open subtasks counts as blocked in the Blocked report, without anything being written to its `blockers`. The reverse is refused: a parent can never block its own subtask, whether you try `tkt block` or `tkt parent` first. Closing it still works, with a note naming how many subtasks are open.

```bash
tkt parent a39d7663e6 896eb890
tkt new title='port the lexer' parent=896eb890
tkt list parent=896eb890
```

**Prose references** are any `[](<uuid>)` in a description or comment. That is markdown link format 8, where the url becomes the display text, so the hash renders as a link. On the way in, `tkt` rewrites a bare `[<uuid>]` into that form. Fossil indexes these references itself, and `tkt show` lists them under `Referenced by`.

Use a prose reference for "see also", and a blocker only when the ticket cannot proceed until the other one closes.

> **Screenshots:** a blocked ticket's detail page is in the [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/#ticket-detail).

<a id="sql"></a>
### Read-Only SQL

The `tkt sql` verb answers the questions the other verbs don't. It runs fossil's sql shell with `--readonly -safe`, so a query can read the tracker but cannot change it, write files, run commands, or open other databases. A failed query exits nonzero. With no query at a terminal, it opens the same read-only shell interactively.

```bash
tkt sql --schema
tkt sql "select status, count(*) as n from ticket group by status;"
```

Writes still go through the verbs, which record each change in fossil's history. The unrestricted shell is `tkt run sql`, for repairs only.

<a id="output"></a>
### Output

The `show`, `list`, `search`, and `todo` verbs print markdown; `list` also takes `-f json`, and `todo` takes `-f json` or `-f md` for a header row. Every plugin command follows the same [CLI contract](https://mattvonrocketstein.github.io/tkt/dev/#cli-contract). On a terminal they add color: status, critical severity, ids, and headings. Color is off when output is piped, when `TERM` is `dumb`, or when `NO_COLOR` or `NOCOLOR` is set, so scripts and agents always get plain text.

<a id="limits"></a>
### Limits

- A value that is a single word starting with a dash, such as `-q`, is refused, because fossil would read it as one of its own options. Multi-word values such as a markdown bullet list are fine.
- The `tkt run` verb passes its arguments to fossil unchanged, destructive commands included. It is the escape hatch, not part of the safe surface.

<!-- header web-ui "Web UI" | Gallery https://mattvonrocketstein.github.io/tkt/gallery/ | Serving #serving | Project Actions https://mattvonrocketstein.github.io/tkt/plugins/actions/ | What Init Changes #init-changes -->

<h2><a id="web-ui"></a>Web UI<a href="#init-changes"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.web-ui.3.dark.svg"><img align=right src="docs/img/hdr/readme.web-ui.3.svg" alt="What Init Changes"></picture></a><a href="https://mattvonrocketstein.github.io/tkt/plugins/actions/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.web-ui.2.dark.svg"><img align=right src="docs/img/hdr/readme.web-ui.2.svg" alt="Project Actions"></picture></a><a href="#serving"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.web-ui.1.dark.svg"><img align=right src="docs/img/hdr/readme.web-ui.1.svg" alt="Serving"></picture></a><a href="https://mattvonrocketstein.github.io/tkt/gallery/"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.web-ui.0.dark.svg"><img align=right src="docs/img/hdr/readme.web-ui.0.svg" alt="Gallery"></picture></a><br clear="all"></h2>
<!-- /header -->

<a id="gallery"></a>
> **Screenshots:** ticket lists, detail pages, reports, diagrams, chat and actions, in light and dark, are on the [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/) page.

<a id="serving"></a>
### Serving

Running `tkt serve` starts fossil's web server in the foreground. The first line it prints is the url, alone on its line:

```text
$ tkt serve
http://localhost:9080/ticket
```

A second line names the tracker and the server's pid, then fossil's own startup line follows.

Each tracker has at most one server. The command records the server's pid and port in `.tkt/tkt.pid` beside the tracker, and a later `serve`, from any terminal, stops that server before starting its own. `tkt stop` ends it from anywhere, and `tkt status` prints its url. The server listens on localhost only, and requests from localhost are logged in as the admin user.

```bash
tkt serve port=9000
tkt status
tkt stop
```

Every project defaults to port 9080, so serving two projects at once collides; `serve` refuses a taken port and says how to change it. To give each project its own port, see [Port](https://mattvonrocketstein.github.io/tkt/config/#port) on the Config page.

To keep it running without a terminal, use `tkt start`. It starts the same server apart from the terminal, waits until it answers, prints the url and returns; `tkt status` and `tkt stop` work on it as on any other. When the server does not come up, it prints what `serve` said and fails.

```text
$ tkt start
http://localhost:9080/ticket
```

<a id="actions"></a>
Project actions, buttons that run project commands such as tests or an agent on a ticket, come from the bundled [actions plugin](https://mattvonrocketstein.github.io/tkt/plugins/actions/).

<a id="init-changes"></a>
### What Init Changes

Running `tkt init` trims the web UI down to a tracker:

> **Screenshots:** the ticket list, reports and new-ticket form are in the [Gallery](https://mattvonrocketstein.github.io/tkt/gallery/#ticket-lists).

| Feature | Behavior |
| --- | --- |
| Home page | The root url goes straight to the ticket list |
| Ticket view | **Close** or **Reopen**, and **Edit or comment**, open the edit form with the fields already set |
| New ticket form | The body goes to the description, and tags can be set |
| Edit form | Appends a markdown comment, and replaces the description in place |

**Reports.** The ticket home page lists these beside Fossil's own **All Tickets**:

- **Open Tickets**, ordered by severity
- **Critical and Severe**
- **Recent Activity**, for the last 30 days
- **By Tag**, with one row per tag
- **Blocked**
- **Recently Closed**
- **Tagged Tickets**

Rows are not color-coded: sort by any column, or click a status, severity, or tag to filter.

**Skin.** Fossil's built-in `blitz`, linked from the header rather than copied, with a dark theme layered on top.

- **Dark** and **Light** in the menu flip the theme; it starts from the browser's color-scheme preference and the choice is kept in local storage, so it is per browser.
- A browser that used the old `?skin=` links still holds Fossil's skin cookie, which overrides the repository skin; open any page with `?skin=` once to clear it.

**Page scripts.** Prism, for syntax highlighting, and mermaid, for diagrams, are fetched from cdnjs once and stored in the tracker as Fossil unversioned files, so the web UI works offline.

- The three main scripts must match hashes pinned in `tkt`.
- Prism grammars are stored for about 50 common languages; a fence in any other language stays plain.
- Storing them adds about 2MB to the tracker.
- If the fetch fails, pages load the scripts from cdnjs, and a later `tkt init` tries again.
- `TKT_HIGHLIGHT=0` and `TKT_MERMAID=0` leave each one out.

Blockers and parents stay command-line only, since `tkt block` and `tkt parent` are what check the ids.

<!-- header agents "Agents & AI" | Rules for Agents #agent-rules | Claude Code Skill #skill | Pi Skill #pi-skill -->

<h2><a id="agents"></a>Agents &amp; AI<a href="#pi-skill"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.agents.2.dark.svg"><img align=right src="docs/img/hdr/readme.agents.2.svg" alt="Pi Skill"></picture></a><a href="#skill"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.agents.1.dark.svg"><img align=right src="docs/img/hdr/readme.agents.1.svg" alt="Claude Code Skill"></picture></a><a href="#agent-rules"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/hdr/readme.agents.0.dark.svg"><img align=right src="docs/img/hdr/readme.agents.0.svg" alt="Rules for Agents"></picture></a><br clear="all"></h2>
<!-- /header -->

You might not know this, but you've already made a deal with your agents.  Either you give them a place to *think into*, or else they will comment-spam a massive amount of chain-of-thought logorrhea into everything they touch.  

Tickets can help, and `tkt` in particular is easy for them to drive.

Most of the things in [Why](https://mattvonrocketstein.github.io/tkt/but-why/) are `fossil ticket` traps that report success, so an agent that falls into one never finds out.  Weaker models hit them constantly, but `tkt` keeps mechanics in code, and things work as expected or fails with a message that names the fix.  After the fail-silent traps are gone, the judgement that's left is promptable.

<a id="agent-rules"></a>

### Rules for Agents

- Pass bodies on stdin, never as arguments, so quoting cannot mangle them.
- Use `tkt show <id>` before `tkt edit <id>`, since edit replaces the whole description.
- Run `tkt search` before `tkt new`, so the same problem is not filed twice.
- Start from `tkt todo` or `tkt triage` to pick work, and `tkt show <id>` before touching a ticket.
- Use `tkt sql` for questions the verbs don't answer. It is read-only, so it is always safe to run.
- Leave `tkt run` and `tkt init --adopt` to the human.

<a id="skill"></a>

### Claude Code Skill

`tkt skill` prints a skill teaching Claude Code how to use `tkt`.  It covers the basics above, plus preferred ticket structure, when to rewrite versus comment, when a ticket may be closed, and how to start the web ui if needed.  The skill ships inside `tkt`, so installing it needs no clone and no second download:

Install `tkt` as in [Install](#install), then confirm it runs:

```bash
# check if tkt is available
tkt version

# global install to ~/.claude
tkt skill install

# automatic on `tkt init` if the folder already has .claude/ folder
tkt skill install --project
```

Start a new Claude Code session, so it loads the skill.

<a id="pi-skill"></a>

### Pi Skill

The skill follows the Agent Skills[^agentskills] format, so pi[^pi] (or others) can use the same install. 

Point pi at the Claude Code skills directory in `~/.pi/agent/settings.json`:

```json
{ "skills": ["~/.claude/skills"] }
```

For a `--project` install, use `{ "skills": ["../.claude/skills"] }` in `.pi/settings.json` instead, since that path resolves relative to `.pi`.

<a id="dev"></a>
Building, testing, and the docs workflow are on the [Development](https://mattvonrocketstein.github.io/tkt/dev/) page.

<a id="why"></a>
Why fossil needs the glue at all, and which of its traps `tkt` works around, is on the [Why](https://mattvonrocketstein.github.io/tkt/but-why/) page.

<a id="references"></a>
## References

[^fossil]: [fossil-scm.org](https://fossil-scm.org)
[^amk]: [github.com/Robot-Wranglers/ape-make](https://github.com/Robot-Wranglers/ape-make)
[^agentskills]: [agentskills.io](https://agentskills.io)
[^pi]: [pi.dev](https://pi.dev)
 