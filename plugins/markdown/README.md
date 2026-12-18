<!-- generated from docs/plugins/markdown.md.j2 by make docs; edit that file instead -->

# markdown

Markdown as data: a text's sections as json, the delta between two texts, and that delta replayed on a third. Each text is a file, `-` for stdin, or a urn.

See also [wiki](../wiki/README.md) and [src](../src/README.md), the usual homes of the markdown it reads.

## CLI

- `tkt markdown json <source> [--urn-base <urn-base>]`

  A text's sections as json: each one's title, level, own text and subsections, or keyed by urn under urn_base.

- `tkt markdown diff <src> <dest> [--json]`

  The edits that take src's sections to dest's: retitle, add, move, body and remove, in the order reconcile replays them.

- `tkt markdown reconcile <delta> <text> [--json]`

  The text with delta, as diff --json gives it, replayed on it; each edit it could not make, and why, on stderr. Exit 1 when there was one; the text is printed either way, and none of it is lost.

Each text is a file, - for stdin, or a urn, whose markdown is read: a ticket's description, a wiki page's body, or one section of either by #name.

## Web UI

This plugin does not contribute a [Web UI](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-web).

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:markdown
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
  "core": true,
  "description": "Markdown as data: a text's sections as json, the delta between two texts, and that delta replayed on a third, over libtkt.markdown."
}
```

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
