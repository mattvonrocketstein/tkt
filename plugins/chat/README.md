<!-- generated from docs/plugins/chat.md.j2 by make docs; edit that file instead -->
# chat


Restyles fossil's `/chat` with the skin and adds it to the menu. See also [forum](https://mattvonrocketstein.github.io/tkt/plugins/forum/).


## CLI

This plugin does not contribute a CLI.

## Web UI

**Chat** in the menu opens fossil's `/chat`, drawn with the tkt skin. It's shown to users with fossil's chat capability.

<table align=center>
<tr><td align="center"><a href="../../docs/img/shots/chat-light.png"><img src="../../docs/img/shots/chat-light.png" width="260" alt="Chat"></a><br><sub>Chat</sub></td><td align="center"><a href="../../docs/img/shots/chat-dark.png"><img src="../../docs/img/shots/chat-dark.png" width="260" alt="Chat, dark"></a><br><sub>Chat, dark</sub></td></tr>
</table>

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

<a id="schema"></a>
## Schema

This plugin does not have a config schema.


## Demo content

`tkt init --demo` posts a demo message as the tracker's first admin. It's posted on every `--demo` run and never by a plain `tkt init`. The text is in [templates/](templates/).


