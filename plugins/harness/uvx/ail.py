# /// script
# requires-python = ">=3.10"
# dependencies = ["pydantic-ai-slim[openai,mcp]==2.71.0"]
# ///
"""src:plugin:harness:uvx/ail.py: one agent turn over the MCP gateway, for harness's run. uv runs it on the host's python with the
packages its header pins; the python inside tkt's binary cannot load them, and never runs this file. It reads one json
request on stdin and writes one json reply on stdout."""

import sys
import sysconfig

if "cosmo" in (sysconfig.get_config_var("HOST_GNU_TYPE") or "") or sys.prefix.startswith("/zip"):
    sys.exit("src:plugin:harness:uvx/ail.py runs on the host's python through uv, never inside tkt's binary")

import asyncio  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402

os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
from pydantic_ai import Agent  # noqa: E402
from pydantic_ai.mcp import MCPToolset  # noqa: E402
from pydantic_ai.messages import ModelResponse  # noqa: E402
from pydantic_ai.models.openai import OpenAIChatModel  # noqa: E402
from pydantic_ai.providers.openai import OpenAIProvider  # noqa: E402


class Turn:
    """One agent turn: resolved instructions and text, and only the gateway's tools it names, which it may call. The
    model is a provider name, or an OpenAI-compatible base_url and model."""

    def __init__(self, req):
        self.instructions, self.text = str(req.get("instructions") or ""), str(req.get("text") or "")
        self.gateway, self.tools = req["gateway"], set(req.get("tools") or [])
        m = req.get("model")
        self.model = (
            OpenAIChatModel(m["model"], provider=OpenAIProvider(base_url=m["base_url"], api_key="none"))
            if isinstance(m, dict)
            else m
        )

    async def run(self):
        mcp = MCPToolset(self.gateway)
        async with mcp:
            agent = Agent(
                self.model,
                instructions=self.instructions or None,
                toolsets=[mcp.filtered(lambda ctx, tool: tool.name in self.tools)],
            )
            result = await agent.run(self.text)
            return {"reply": result.output, "spent": spent(result.all_messages())}


def spent(messages):
    """Each answer's model and usage, as the jobs ledger records them."""
    usage = ("input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens")
    return [
        {"model": m.model_name, "usage": {k: getattr(m.usage, k, 0) for k in usage}}
        for m in messages
        if isinstance(m, ModelResponse) and m.usage is not None
    ]


def main():
    try:
        print(json.dumps(asyncio.run(Turn(json.loads(sys.stdin.read() or "{}")).run())))
    except Exception as e:
        print(json.dumps({"error": "%s: %s" % (type(e).__name__, e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
