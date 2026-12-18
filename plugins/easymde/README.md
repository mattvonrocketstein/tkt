<!-- generated from docs/plugins/easymde.md.j2 by make docs; edit that file instead -->

# easymde

[EasyMDE](https://github.com/Ionaru/easy-markdown-editor), vendored with [CodeMirror](https://codemirror.net/5/), as a markdown editor for src files and for ticket and wiki bodies.

See also [markdown](../markdown/README.md) for editing by section, and [src](../src/README.md) for the file pages it edits.

## CLI

This plugin does not contribute a CLI.

## Web UI

No page of its own. **EasyMDE** is an edit mode on a markdown file, a ticket and a wiki page: it opens the text in the editor, and **Save** writes it back.

A file is saved whole, or only the lines its urn names. A save is refused when the file changed after the editor read it.

```text
urn:tkt:src:git::docs/dev.md;view=easymde
urn:tkt:src:git::docs/dev.md#L10-20;view=easymde
```

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:easymde
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route           | Summary                                                                                                                                                                                                            |
| ------ | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| POST   | `/easymde/body` | A resource's body, the field its kind keeps its markdown in, read; with text, that text written to it first. Refused unless it comes from a page on this server.                                                   |
| POST   | `/easymde/save` | The text written to the src the urn names, only its lines when it names lines; with was, the text read before, refused when the file no longer holds it there; refused unless it comes from a page on this server. |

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
  "description": "EasyMDE, vendored, as a markdown editor for src files and ticket and wiki bodies.",
  "routes": {
    "src": {
      "easymde": "/g/{src}?view=easymde"
    }
  },
  "urn_actions": [
    {
      "name": "easymde",
      "label": "EasyMDE",
      "hint": "Edit: EasyMDE",
      "icon": "markdown",
      "ui": "easymde.easymde",
      "urn": [
        "urn:tkt:src:git:*:*.md",
        "urn:tkt:src:git:*:*.md.j2",
        "urn:tkt:src:fs:*:*.md",
        "urn:tkt:src:fs:*:*.md.j2",
        "urn:tkt:(ticket|wiki):*"
      ],
      "tags": [
        "mode"
      ]
    }
  ],
  "skin": [
    {
      "pages": [
        "*"
      ],
      "js": [
        "easymde.js"
      ]
    }
  ]
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
