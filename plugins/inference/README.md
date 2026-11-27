<!-- generated from docs/plugins/inference.md.j2 by make docs; edit that file instead -->
# inference


A page that lists each inference server and the models it serves.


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

<a id="roles"></a>
## Roles

This plugin does not contribute roles.

<a id="tools"></a>
## Tools

This plugin does not contribute tools.

<a id="config"></a>
## Config

The plugin's defaults, from [tkt.json](tkt.json): three monitored inference servers, with `llama` and `localai` disabled.

```json
{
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


<a id="schema"></a>
## Schema

This plugin does not have a config schema.




