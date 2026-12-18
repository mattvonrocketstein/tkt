<!-- generated from docs/plugins/anthropic.md.j2 by make docs; edit that file instead -->

# anthropic

Configuration-only plugin, this registers Claude models with the [harness](../harness/README.md) plugin, describes agents, models, and a classifier, each run through the `claude` command line (no support for API keys yet).

Contributed config just makes the model definitions available; claude-code is not installed, nothing is downloaded, and project config must still set config for the *default* agent.

For models on local servers instead, see [inference](../inference/README.md).

## CLI

This plugin does not contribute a CLI.

## Web UI

This plugin does not contribute a [Web UI](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-web).

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:anthropic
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

````json
{
  "description": "Anthropic's Claude as agents and a classifier for the harness, each run through the `claude` command line by one of its command templates, its stream-json read by the template's jq filter. It names no default agent.",
  "templates": {
    "anthropic/claude": {
      "cmd": "claude -p {prompt} --model {model} --append-system-prompt {system} --strict-mcp-config --no-chrome --setting-sources '' --permission-mode dontAsk {grants} {extra} --settings '{\"showThinkingSummaries\":true}' --output-format stream-json --verbose --include-partial-messages",
      "filter": [
        "def log: stderr | empty;",
        "def kind: if type == \"object\" then .type else null end;",
        "def raw($nl): \"\\(if $nl then \"\" else \"\\n\" end)\\(tojson)\\n\" | log;",
        "def said: if kind == \"stream_event\" then .event | objects | .delta | objects | select(.type == \"thinking_delta\" or .type == \"text_delta\") | (.thinking // .text) | strings else empty end;",
        "def sh: map(if test(\"^[A-Za-z0-9_./=:,+@%-]+$\") then . else @sh end) | join(\" \");",
        "def fence($c; $d): \"```bash\\n\\(if $d then \"# \\($d)\\n\" else \"\" end)\\($c)\\n```\";",
        "def opt($f; $v): if $v == null or $v == false then [] elif $v == true then [$f] else [$f, ($v | tostring)] end;",
        "def fenced: .input as $i",
        "  | if .name == \"Bash\" and ($i.command | type) == \"string\" then fence($i.command; $i.description)",
        "  elif .name == \"Read\" and ($i.file_path | type) == \"string\" then",
        "    fence(if $i.offset or $i.limit then \"sed -n '\\($i.offset // 1),\\(if $i.limit then ($i.offset // 1) + $i.limit - 1 else \"$\" end)p' \\([$i.file_path] | sh)\" else \"cat \\([$i.file_path] | sh)\" end; \"Read\")",
        "  elif .name == \"Grep\" and ($i.pattern | type) == \"string\" then",
        "    fence(([\"rg\"] + opt(\"-i\"; $i[\"-i\"]) + opt(\"-n\"; $i[\"-n\"]) + opt(\"-A\"; $i[\"-A\"]) + opt(\"-B\"; $i[\"-B\"]) + opt(\"-C\"; $i[\"-C\"] // $i.context)",
        "      + (if ($i.output_mode // \"files_with_matches\") == \"files_with_matches\" then [\"-l\"] elif $i.output_mode == \"count\" then [\"-c\"] else [] end)",
        "      + opt(\"--glob\"; $i.glob) + opt(\"--type\"; $i.type) + [\"--\", $i.pattern] + (if $i.path then [$i.path] else [] end) | sh); \"Grep\")",
        "  else tojson end;",
        "def tool: . as $b | try fenced catch ($b | tojson);",
        "def show($nl):",
        "  if type != \"object\" then",
        "    raw($nl)",
        "  elif .type == \"stream_event\" then",
        "    said | log",
        "  elif .type == \"assistant\" then",
        "    .message | objects | .content | arrays | .[] | objects | select(.type == \"tool_use\") | \"\\(if $nl then \"\" else \"\\n\" end)\\(tool)\\n\" | log",
        "  elif .type == \"result\" then",
        "    (\"\\n\" | log),",
        "    ({type, subtype, num_turns, duration_ms, total_cost_usd, usage, modelUsage} | tojson + \"\\n\" | log),",
        "    (if .structured_output != null then (tojson + \"\\n\") else ((.result | if type == \"string\" then . elif . == null then \"\" else tojson end) + \"\\n\") end),",
        "    (if .is_error then \"claude: \\((.result | strings | select(length > 0)) // .subtype // \"error\")\\n\" | halt_error(1) else empty end)",
        "  else empty end;",
        "foreach (inputs, {type: \"eof\"}) as $e ({done: false, nl: true, was: true};",
        "  .was = .nl",
        "  | .done = (.done or (($e | kind) == \"result\"))",
        "  | .nl as $was | .nl = ([$e | said] | if length > 0 then (add | endswith(\"\\n\")) elif any($e | objects | .message | objects | .content | arrays | .[] | objects; .type == \"tool_use\") then true else $was end);",
        "  if ($e | kind) == \"eof\" then (if .done then empty else \"claude: the stream ended with no result\\n\" | halt_error(1) end)",
        "  else .was as $nl | $e | try show($nl) catch ($e | raw($nl)) end)"
      ]
    },
    "anthropic/claude-schema": {
      "cmd": "claude -p {prompt} --model {model} {grants} --permission-mode dontAsk --system-prompt 'Read what the answer depends on. Answer only through the schema.' --strict-mcp-config --no-chrome --setting-sources '' --no-session-persistence --json-schema {schema} {extra} --settings '{\"showThinkingSummaries\":true}' --output-format stream-json --verbose --include-partial-messages",
      "filter": [
        "def log: stderr | empty;",
        "def kind: if type == \"object\" then .type else null end;",
        "def raw($nl): \"\\(if $nl then \"\" else \"\\n\" end)\\(tojson)\\n\" | log;",
        "def said: if kind == \"stream_event\" then .event | objects | .delta | objects | select(.type == \"thinking_delta\" or .type == \"text_delta\") | (.thinking // .text) | strings else empty end;",
        "def sh: map(if test(\"^[A-Za-z0-9_./=:,+@%-]+$\") then . else @sh end) | join(\" \");",
        "def fence($c; $d): \"```bash\\n\\(if $d then \"# \\($d)\\n\" else \"\" end)\\($c)\\n```\";",
        "def opt($f; $v): if $v == null or $v == false then [] elif $v == true then [$f] else [$f, ($v | tostring)] end;",
        "def fenced: .input as $i",
        "  | if .name == \"Bash\" and ($i.command | type) == \"string\" then fence($i.command; $i.description)",
        "  elif .name == \"Read\" and ($i.file_path | type) == \"string\" then",
        "    fence(if $i.offset or $i.limit then \"sed -n '\\($i.offset // 1),\\(if $i.limit then ($i.offset // 1) + $i.limit - 1 else \"$\" end)p' \\([$i.file_path] | sh)\" else \"cat \\([$i.file_path] | sh)\" end; \"Read\")",
        "  elif .name == \"Grep\" and ($i.pattern | type) == \"string\" then",
        "    fence(([\"rg\"] + opt(\"-i\"; $i[\"-i\"]) + opt(\"-n\"; $i[\"-n\"]) + opt(\"-A\"; $i[\"-A\"]) + opt(\"-B\"; $i[\"-B\"]) + opt(\"-C\"; $i[\"-C\"] // $i.context)",
        "      + (if ($i.output_mode // \"files_with_matches\") == \"files_with_matches\" then [\"-l\"] elif $i.output_mode == \"count\" then [\"-c\"] else [] end)",
        "      + opt(\"--glob\"; $i.glob) + opt(\"--type\"; $i.type) + [\"--\", $i.pattern] + (if $i.path then [$i.path] else [] end) | sh); \"Grep\")",
        "  else tojson end;",
        "def tool: . as $b | try fenced catch ($b | tojson);",
        "def show($nl):",
        "  if type != \"object\" then",
        "    raw($nl)",
        "  elif .type == \"stream_event\" then",
        "    said | log",
        "  elif .type == \"assistant\" then",
        "    .message | objects | .content | arrays | .[] | objects | select(.type == \"tool_use\") | \"\\(if $nl then \"\" else \"\\n\" end)\\(tool)\\n\" | log",
        "  elif .type == \"result\" then",
        "    (\"\\n\" | log),",
        "    ({type, subtype, num_turns, duration_ms, total_cost_usd, usage, modelUsage} | tojson + \"\\n\" | log),",
        "    (if .structured_output != null then (tojson + \"\\n\") else ((.result | if type == \"string\" then . elif . == null then \"\" else tojson end) + \"\\n\") end),",
        "    (if .is_error then \"claude: \\((.result | strings | select(length > 0)) // .subtype // \"error\")\\n\" | halt_error(1) else empty end)",
        "  else empty end;",
        "foreach (inputs, {type: \"eof\"}) as $e ({done: false, nl: true, was: true};",
        "  .was = .nl",
        "  | .done = (.done or (($e | kind) == \"result\"))",
        "  | .nl as $was | .nl = ([$e | said] | if length > 0 then (add | endswith(\"\\n\")) elif any($e | objects | .message | objects | .content | arrays | .[] | objects; .type == \"tool_use\") then true else $was end);",
        "  if ($e | kind) == \"eof\" then (if .done then empty else \"claude: the stream ended with no result\\n\" | halt_error(1) end)",
        "  else .was as $nl | $e | try show($nl) catch ($e | raw($nl)) end)"
      ]
    }
  },
  "classifiers": {
    "haiku": {
      "backend": "cli",
      "template": "anthropic/claude-schema",
      "model": "haiku",
      "grants": [
        "project/read"
      ]
    },
    "opus-schema": {
      "backend": "cli",
      "template": "anthropic/claude-schema",
      "model": "opus",
      "timeout": 1800,
      "grants": [
        "project/read",
        "project/automation",
        "mcp/git/read-only",
        "mcp/gateway"
      ]
    }
  },
  "agents": {
    "opus": {
      "backend": "cli",
      "template": "anthropic/claude",
      "model": "opus",
      "timeout": 900,
      "tags": [
        "claude"
      ],
      "grants": [
        "project/read",
        "project/write",
        "project/automation",
        "project/shell",
        "jobs/write",
        "harness/web",
        "harness/tkt",
        "mcp/gateway",
        "mcp/git/read-only",
        "mcp/skills"
      ]
    },
    "sonnet": {
      "backend": "cli",
      "template": "anthropic/claude",
      "model": "sonnet",
      "timeout": 900,
      "tags": [
        "claude"
      ],
      "grants": [
        "project/read",
        "project/write",
        "project/automation",
        "project/shell",
        "jobs/write",
        "harness/web",
        "harness/tkt",
        "mcp/gateway",
        "mcp/git/read-only",
        "mcp/skills"
      ]
    },
    "haiku": {
      "backend": "cli",
      "template": "anthropic/claude",
      "model": "haiku",
      "timeout": 300,
      "tags": [
        "claude"
      ],
      "grants": [
        "project/read",
        "project/write",
        "project/automation",
        "harness/web",
        "harness/tkt",
        "mcp/gateway",
        "mcp/skills"
      ]
    }
  }
}
````

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
