<!-- generated from docs/plugins/inference.md.j2 by make docs; edit that file instead -->

# inference

A page that lists each inference server and the models it serves.

Its servers start and stop on the [services](../services/README.md) page, and the agents that use them are set in [harness](../harness/README.md). For Claude models, see [anthropic](../anthropic/README.md).

## CLI

This plugin does not contribute a CLI.

## Web UI

**Inference** in the Agents menu shows an Inference Servers card with a tab per service whose `kind` is `inference`, disabled ones included. A tab fetches its models the first time it's shown, from `/models?server=<name>` under the page; `/models` alone gives every server's as json.

Models are listed through each server's OpenAI-compatible api, so any engine works:

```bash
curl -s http://127.0.0.1:11434/v1/models
```

An engine with more to say adds it by model id: for `ollama`, family, parameters, quantization and size.

An agent whose `backend` is one of these services is asked through the same api; see its bots under [bots](https://mattvonrocketstein.github.io/tkt/plugins/bots/).

<a id="resource-urn"></a>

## Resource URN

The plugin's [urn](https://mattvonrocketstein.github.io/tkt/addressing/#urns):

```text
urn:tkt:plugin:inference
```

<a id="data-api"></a>

## Data API

Its routes, under the [Data API](https://mattvonrocketstein.github.io/tkt/api/):

| Method | Route                                                                                                                                     | Summary                                                                                   |
| ------ | ----------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| GET    | `/inference/`: `urn:tkt:plugin:inference` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a> | One models card with a tab per inference server.                                          |
| GET    | `/inference/models` <a class="section-protocol-badge" href="https://mattvonrocketstein.github.io/tkt/api/">json</a>                       | Every server's models as json, or one server's with server; fossil keeps name for itself. |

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

The plugin's defaults, from [tkt.json](tkt.json): three monitored inference servers, with `llama` and `localai` disabled.

```json
{
  "description": "A page that lists each inference server and the models it serves.",
  "menu": [
    {
      "label": "Inference",
      "icon": "cpu",
      "group": "agents"
    }
  ],
  "services": {
    "ollama": {
      "label": "Ollama",
      "description": "A local server that pulls and runs open-weight models on demand. See the [Ollama docs](https://docs.ollama.com).",
      "type": "monitored",
      "port": 11434,
      "cmd": [
        "ollama",
        "serve"
      ],
      "env": {
        "OLLAMA_HOST": "127.0.0.1:{port}"
      },
      "kind": "inference",
      "engine": "ollama",
      "base_url": "http://localhost:11434/v1",
      "health": "/api/version"
    },
    "llama": {
      "label": "llama.cpp",
      "description": "The `llama-server` from [llama.cpp](https://github.com/ggml-org/llama.cpp): a lightweight server for one GGUF model at a time, with an OpenAI-compatible API under `/v1`. See the [server docs](https://github.com/ggml-org/llama.cpp/tree/master/tools/server).",
      "type": "monitored",
      "port": 8080,
      "enabled": false,
      "cmd": [
        "llama-server",
        "--host",
        "127.0.0.1",
        "--port",
        "{port}"
      ],
      "kind": "inference",
      "engine": "llama.cpp",
      "base_url": "http://localhost:8080/v1",
      "health": "/health"
    },
    "localai": {
      "label": "LocalAI",
      "description": "A drop-in, OpenAI-compatible local server that runs models across several backends, for text, images and audio. See the [LocalAI docs](https://localai.io/docs/).",
      "type": "monitored",
      "port": 8080,
      "enabled": false,
      "kind": "inference",
      "engine": "localai",
      "base_url": "http://localhost:8080/v1",
      "health": "/readyz"
    }
  }
}
```

See [Services](https://mattvonrocketstein.github.io/tkt/config/#services) for their keys.

</details>

<a id="schema"></a>

## Schema

This plugin does not have a [config schema](https://mattvonrocketstein.github.io/tkt/plugin-overview/#contract-config).
