import json
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from google.genai import types
from titan.config import MCP_SANDBOX_PATH


def server_params():
    if not MCP_SANDBOX_PATH:
        raise ValueError("Set MCP_SANDBOX_PATH to enable the filesystem agent.")
    return StdioServerParameters(
        command="npx.cmd" if __import__("os").name == "nt" else "npx",
        args=["-y", "@modelcontextprotocol/server-filesystem", MCP_SANDBOX_PATH],
    )


def declarations_from_tools(tools):
    declarations = [
        types.FunctionDeclaration(name=tool.name, description=tool.description,
                                  parameters_json_schema=tool.input_schema)
        for tool in tools
    ]
    return types.Tool(function_declarations=declarations), {tool.name for tool in tools}


def serialize_result(result):
    return {"is_error": bool(result.is_error),
            "content": [item.model_dump(mode="json", exclude_none=True) for item in result.content]}


async def discover_tools():
    async with stdio_client(server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.list_tools()
            return declarations_from_tools(result.tools)


async def call_tool(name, args):
    async with stdio_client(server_params()) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            result = await session.call_tool(name, args)
            return serialize_result(result)
