<!-- generated from docs/plugins/chat.md.j2 by make docs; edit that file instead -->

# chat

A thin wrapper on Fossil's baseline `/chat`, similar to the [forum](https://mattvonrocketstein.github.io/tkt/plugins/forum/) extension. This restyles fossil's `/chat` with the skin and adds it to the menu. Not to be confused with [session](../session/README.md), where conversations with agents happen on [ircd](../ircd/README.md), or with harness's [mchat](../harness/README.md#mchat), a chat with one model.

## CLI

This plugin does not contribute a CLI.

## Web UI

**Chat** in the menu opens fossil's `/chat`, drawn with the tkt skin. It's shown to users with fossil's chat capability.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/chat-dark.png"><img src="../../docs/img/shots/chat-dark.png" width="390" alt="Chat"></a><br><sub>Chat</sub></td></tr>
</table>

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:chat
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
  "description": "Restyles fossil's `/chat` with the skin and adds it to the menu.",
  "init": [
    "demo"
  ],
  "route": "/c",
  "menu": [
    {
      "label": "Chat",
      "icon": "message-circle",
      "tooltip": "Chat",
      "url": "/chat",
      "cap": "C",
      "group": "coordination"
    }
  ],
  "skin": [
    {
      "pages": [
        "chat"
      ],
      "css": [
        "chat.css"
      ],
      "js": [
        "chat.js"
      ]
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).

## Demo content

`tkt init --demo` posts a demo message as the tracker's first admin. It's posted on every `--demo` run and never by a plain `tkt init`. The text is in [templates/](templates/).
