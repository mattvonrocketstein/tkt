<!-- generated from docs/plugins/session.md.j2 by make docs; edit that file instead -->

# session

A conversation about a ticket, wiki page, board or prompt, held in its own channel on the [ircd](../ircd/README.md) server, where the [bots](../bots/README.md) of every agent are invited. The web client is gamja[^gamja].

Not to be confused with [chat](../chat/README.md), fossil's own chat, or harness's [mchat](../harness/README.md#mchat), a chat with one model.

## CLI

This plugin does not contribute a CLI.

## Web UI

**Session** in the menu opens the web client, signed in as your fossil user, with tabs for the agents', models' and tools' channels. Add `channels=a,b` to the address to join just those.

On a ticket or wiki page, the **Chat** action, or the `s` shortcut, opens its channel in a card on the page. A kanban board's main menu links to the board's channel.

A source's channel has its urn as the topic:

| Source         | Channel                                    | Urn                          |
| -------------- | ------------------------------------------ | ---------------------------- |
| ticket         | `#t-<id>`, ten characters of the id        | `urn:tkt:irc:t-<id>`         |
| ticket section | `#ts-<id>-<slug>`, with the section posted | `urn:tkt:irc:ts-<id>-<slug>` |
| wiki page      | `#w-<page>`                                | `urn:tkt:irc:w-<page>`       |
| board          | `#b-<board>`                               | `urn:tkt:irc:b-<board>`      |
| prompt         | `#p-<name>`, with its text posted          | `urn:tkt:irc:p-<name>`       |

A bot in a channel is `urn:tkt:irc:<bot>@<channel>`.

These channels are made on demand and not registered: once the last person leaves, the bots leave too, and the channel and its history are gone.

```text
/session/ticket/<id>
/session/kanban/<board>
/session/<channel>
```

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:session
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method   | Route                                                                                                                  | Summary                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             |
| -------- | ---------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GET      | `/session/` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>            | gamja in a card. channels=a,b joins just those, else the configured autojoin; with init=1 the page sets up each ticket or wiki channel among them once gamja has joined it; say=text then sends text as the user. store=local is the singleton client, which keeps its nick and open channels in the browser, where every other client keeps nothing. kind=kanban with id=board joins that source's own channel and sets it up, as session.channel names a source. A name is the one channel of a path link, joined and set up in place of any of those. Its frame carries its urn. |
| POST     | `/session/init`                                                                                                        | Sets up the ticket and wiki channels in channels=a,b; the page calls it once gamja has joined them.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 |
| GET      | `/session/config.json` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> |                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                     |
| GET      | `/session/<path:name>` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | One channel, which the page joins and sets up: a source's, named in the path by its kind and id, as kanban/default, else the one the path names without its #.                                                                                                                                                                                                                                                                                                                                                                                                                      |
| JSON-RPC | `session.*`                                                                                                            | Each method's params are in `rpc.describe`.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         |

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
  "kind": "irc",
  "description": "Where the context of a conversation about a ticket, wiki page, board or prompt comes together, as `libtkt.session`.",
  "menu": [
    {
      "label": "Session",
      "icon": "section-sign",
      "tooltip": "Session: Chat with Resource"
    }
  ],
  "shortcut": [
    {
      "key": "s",
      "call": "session.open",
      "label": "session",
      "hint": "chat about this ticket, wiki page, board or file; elsewhere, the irc page"
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "session.js"
      ]
    }
  ],
  "urn_actions": [
    {
      "name": "chat",
      "label": "Chat",
      "icon": "poly-pentachoron-deep-zoom-rapid",
      "ui": "ui.chat",
      "urn": [
        "urn:tkt:(ticket|wiki):*",
        "urn:tkt:(ticket|wiki):*:*:/*",
        "urn:tkt:kanban:*",
        "urn:tkt:src:git:*:*",
        "urn:tkt:src:fs:*:*",
        "urn:tkt:mcp:prompts:*",
        "urn:tkt:mcp:tools:*"
      ],
      "tags": [
        "mainmenu"
      ]
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

<a id="rpc"></a>

## RPC

Published through [jsonrpc](https://mattvonrocketstein.github.io/tkt/plugins/jsonrpc/) while the plugin is active.

| Method            | Params                            | Result                                                                                                      |
| ----------------- | --------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| `session.channel` | `urn`, or `kind` and `id`         | The channel of a ticket, wiki page, board or prompt, the agents invited, and a client address that joins it |
| `session.begin`   | `agent`, `channel`, `text`        | The `job` of an ask, started before its run                                                                 |
| `session.ask`     | `agent`, `channel`, `text`, `job` | One read-only run of that agent on `text`, as the bots use it, run as a job                                 |
| `session.context` | `channel`                         | What an agent asked there reads: `kind`, `name`, `urn` and `lines`                                          |

<a id="references"></a>

## References

[^gamja]: gamja: [codeberg.org/emersion/gamja](https://codeberg.org/emersion/gamja)
