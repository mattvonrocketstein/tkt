<!-- generated from docs/plugins/forum.md.j2 by make docs; edit that file instead -->

# forum

A thin wrapper on Fossil's baseline forum. Accessible from the command line as `tkt forum`, plus a new web skin for the forum pages and a menu entry. See also the extension of [baseline chat](https://mattvonrocketstein.github.io/tkt/plugins/chat/).

## CLI

- `tkt forum list [-f default|json | --json]`

  The threads, most recently active first

- `tkt forum show <id>`

  One thread, its replies included

- `tkt forum post title=<title>`

  Start a thread

- `tkt forum reply <id>`

  Reply to a post

post and reply read markdown from stdin, else $EDITOR, and print the new post's id.

An id is a post id or any unique prefix of one. Posts are written as `$USER`, and show on the web like any other post.

## Web UI

**Forum** in the menu opens fossil's `/forum`, drawn with the tkt skin.

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:forum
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
  "description": "`tkt forum` for listing, reading, posting and replying, plus a skin and menu entry for the forum pages.",
  "init": [
    "demo"
  ],
  "route": "/f",
  "kinds": {
    "forum": {
      "icon": "messages"
    }
  },
  "shortcut": [
    {
      "key": "f",
      "url": "/forum",
      "label": "forum",
      "hint": "the forum's threads"
    }
  ],
  "menu": [
    {
      "label": "Forum",
      "icon": "messages",
      "tooltip": "Forum",
      "url": "/forum",
      "cap": "2",
      "group": "coordination"
    }
  ],
  "skin": [
    {
      "pages": [
        "forum",
        "forumpost",
        "forumnew",
        "forumedit",
        "forumthread"
      ],
      "css": [
        "forum.css"
      ],
      "js": [
        "forum.js"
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

`tkt init --demo` posts a demo thread, *Demo thread: what the tkt forum looks like*, with one reply, as the tracker's first admin. Its text says it's a demo and can be deleted. It's posted on every `--demo` run and never by a plain `tkt init`. The text is in [templates/](templates/).
