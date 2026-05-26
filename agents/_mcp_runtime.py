"""Shared runtime helpers for MCP-backed agents.

Each agent runs an Anthropic tool-use loop where the available tools are
the live tools advertised by an MCP server (FastMCP, HTTP transport).
The loop:

  1. Lists tools from the MCP server and exposes them to Claude.
  2. Sends the agent's system + user prompt.
  3. If Claude requests a tool, calls it on the MCP server and feeds the
     result back as a `tool_result` content block.
  4. Stops when Claude returns `stop_reason == "end_turn"` (or after a
     hard cap on iterations).

The final assistant message is expected to contain a single JSON object
matching the agent's output schema. `parse_json_payload` extracts it
robustly even if the model wraps it in prose.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

import anthropic
from fastmcp import Client


MODEL_ID = os.getenv("LOAN_AGENT_MODEL", "claude-sonnet-4-6")
MAX_TOOL_ITERATIONS = 8


def _mcp_to_anthropic_tools(mcp_tools: list[Any]) -> list[dict[str, Any]]:
    """Translate FastMCP tool descriptors into Anthropic tool definitions."""
    out: list[dict[str, Any]] = []
    for tool in mcp_tools:
        schema = getattr(tool, "inputSchema", None) or {"type": "object", "properties": {}}
        # Anthropic requires a top-level object schema.
        if schema.get("type") != "object":
            schema = {"type": "object", "properties": {}}
        out.append(
            {
                "name": tool.name,
                "description": (tool.description or tool.name)[:1024],
                "input_schema": schema,
            }
        )
    return out


def _serialize_tool_result(result: Any) -> str:
    """Convert a FastMCP CallToolResult into a string Claude can consume."""
    # FastMCP returns a CallToolResult-like object with `.data` or `.content`.
    payload: Any
    if hasattr(result, "data") and result.data is not None:
        payload = result.data
    elif hasattr(result, "structured_content") and result.structured_content is not None:
        payload = result.structured_content
    elif hasattr(result, "content"):
        # content is a list of TextContent / etc.
        chunks: list[str] = []
        for block in result.content:
            text = getattr(block, "text", None)
            if text is not None:
                chunks.append(text)
            else:
                chunks.append(str(block))
        payload = "\n".join(chunks)
    else:
        payload = result
    try:
        return json.dumps(payload, default=str)
    except (TypeError, ValueError):
        return str(payload)


_JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)


def parse_json_payload(text: str) -> dict[str, Any]:
    """Extract the first JSON object found in the model's text reply."""
    text = text.strip()
    # Strip ```json fences if present.
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    if fence:
        return json.loads(fence.group(1))
    match = _JSON_OBJECT_RE.search(text)
    if not match:
        raise ValueError(f"No JSON object found in model output: {text[:200]}")
    return json.loads(match.group(0))


async def run_mcp_agent(
    *,
    mcp_url: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 1500,
    audit: list[dict[str, Any]] | None = None,
    agent_name: str = "agent",
) -> dict[str, Any]:
    """Run one full agent turn against a single MCP server.

    Returns the parsed JSON payload from Claude's final assistant message.
    Appends per-tool-call entries to `audit` (when supplied) so the
    orchestrator can build a full audit trail.
    """
    client = anthropic.Anthropic()

    async with Client(mcp_url) as mcp_client:
        mcp_tools = await mcp_client.list_tools()
        tool_defs = _mcp_to_anthropic_tools(mcp_tools)

        messages: list[dict[str, Any]] = [{"role": "user", "content": user_prompt}]

        for _ in range(MAX_TOOL_ITERATIONS):
            response = client.messages.create(
                model=MODEL_ID,
                max_tokens=max_tokens,
                system=system_prompt,
                tools=tool_defs,
                messages=messages,
            )

            # Append the assistant turn verbatim so tool_use IDs stay intact.
            assistant_blocks = [block.model_dump() for block in response.content]
            messages.append({"role": "assistant", "content": assistant_blocks})

            if response.stop_reason != "tool_use":
                # Final answer — pull the last text block and parse JSON.
                text_chunks = [b["text"] for b in assistant_blocks if b.get("type") == "text"]
                return parse_json_payload("\n".join(text_chunks))

            # Resolve every tool_use block in this turn.
            tool_results: list[dict[str, Any]] = []
            for block in assistant_blocks:
                if block.get("type") != "tool_use":
                    continue
                tool_name = block["name"]
                tool_args = block.get("input", {}) or {}
                try:
                    result = await mcp_client.call_tool(tool_name, tool_args)
                    serialized = _serialize_tool_result(result)
                    is_error = False
                except Exception as exc:  # noqa: BLE001
                    serialized = json.dumps({"error": str(exc)})
                    is_error = True

                if audit is not None:
                    audit.append(
                        {
                            "agent": agent_name,
                            "tool": tool_name,
                            "args": tool_args,
                            "result_preview": serialized[:400],
                            "error": is_error,
                        }
                    )

                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block["id"],
                        "content": serialized,
                        "is_error": is_error,
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        raise RuntimeError(f"{agent_name}: exceeded MAX_TOOL_ITERATIONS without producing a final answer")
