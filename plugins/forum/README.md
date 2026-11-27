<!-- generated from docs/plugins/forum.md.j2 by make docs; edit that file instead -->
# forum


Fossil's forum from the command line as `tkt forum`, plus a skin for the forum pages and a menu entry. See also [chat](https://mattvonrocketstein.github.io/tkt/plugins/chat/).


## CLI

| Command | Effect |
| --- | --- |
| `tkt forum list [-f default\|json \| --json]` | The threads, most recently active first |
| `tkt forum show <id>` | One thread, its replies included |
| `tkt forum post title=<title>` | Start a thread |
| `tkt forum reply <id>` | Reply to a post |

post and reply read markdown from stdin, else $EDITOR, and print the new post's id.

An id is a post id or any unique prefix of one. Posts are written as `$USER`, and show on the web like any other post.

## Web UI

**Forum** in the menu opens fossil's `/forum`, drawn with the tkt skin.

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
  "shortcut": [
    {
      "key": "f",
      "url": "/forum",
      "label": "forum"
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

<a id="schema"></a>
## Schema

This plugin does not have a config schema.


## Demo content

`tkt init --demo` posts a demo thread, *Demo thread: what the tkt forum looks like*, with one reply, as the tracker's first admin. Its text says it's a demo and can be deleted. It's posted on every `--demo` run and never by a plain `tkt init`. The text is in [templates/](templates/).


