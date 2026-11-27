<!-- generated from docs/plugins/session.md.j2 by make docs; edit that file instead -->
# session


A conversation about a ticket, wiki page, board or prompt, held in its own channel on the [ircd](ircd.md) server, where the [bots](bots.md) of every agent are invited. The web client is gamja[^gamja].


## CLI

This plugin does not contribute a CLI.

## Web UI

**Session** in the menu opens the web client, signed in as your fossil user, with tabs for the agents', models' and tools' channels. Add `channels=a,b` to the address to join just those.

On a ticket or wiki page, the **Chat** action, or the `s` shortcut, opens its channel in a card on the page. A kanban board's submenu links to the board's channel.

A source's channel has its urn as the topic:

| Source | Channel | Urn |
| --- | --- | --- |
| ticket | `#t-<id>`, ten characters of the id | `urn:tkt:irc:t-<id>` |
| wiki page | `#w-<page>` | `urn:tkt:irc:w-<page>` |
| board | `#b-<board>` | `urn:tkt:irc:b-<board>` |
| prompt | `#p-<name>`, with its text posted | `urn:tkt:irc:p-<name>` |

A bot in a channel is `urn:tkt:irc:<bot>@<channel>`.

These channels are made on demand and not registered: once the last person leaves, the bots leave too, and the channel and its history are gone.

```text
/ext/tkt/plugin/session/ticket/<id>
/ext/tkt/plugin/session/kanban/<board>
/ext/tkt/plugin/session/<channel>
```

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json):

```json
{
  "kind": "irc",
  "description": "Where the context of a conversation about a ticket, wiki page, board or prompt comes together, as `libtkt.session`.",
  "menu": [
    {
      "label": "Session",
      "icon": "hash",
      "tooltip": "Session"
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
  "actions": [
    {
      "name": "session-wiki-chat",
      "label": "Chat",
      "icon": "messages",
      "scope": "wiki",
      "script": "const found = await rpc.call('session.channel', {kind: 'wiki', id: ctx.wiki_page, seed: false});\nconst card = tktUi.frameCard(found.channel, found.url, {key: 'irc-chat', ready: 'message'});\ncard.querySelector('iframe').dataset.init = found.channel;\nconst base = found.url.split('/vendor/')[0];\nif (!window.tktIrcTyping) document.head.appendChild(Object.assign(document.createElement('script'), {src: base + '/typing.js'}));\nif (!window.tktIrcFrame) { const s = document.createElement('script'); s.src = base + '/frame.js'; s.dataset.css = base + '/gamja.css'; document.head.appendChild(s); }\nreturn 'inviting ' + (found.agents.join(', ') || 'no agents') + ' to ' + found.channel + ' once you have joined';"
    }
  ]
}
```

<a id="schema"></a>
## Schema

This plugin does not have a config schema.


<a id="rpc"></a>
## RPC

Published through [jsonrpc](https://mattvonrocketstein.github.io/tkt/plugins/jsonrpc/) while the plugin is active.

| Method | Params | Result |
| --- | --- | --- |
| `session.channel` | `urn`, or `kind` and `id` | The channel of a ticket, wiki page, board or prompt, the agents invited, and a client address that joins it |
| `session.ask` | `agent`, `channel`, `text` | One read-only run of that agent on `text`, as the bots use it |
| `session.context` | `channel` | What an agent asked there reads: `kind`, `name`, `urn` and `lines` |

[^gamja]: gamja: [codeberg.org/emersion/gamja](https://codeberg.org/emersion/gamja)


<a id="references"></a>
## References

