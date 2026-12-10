from titan.tools.builtin_tools import HANDOFF_TOOLS

ROUTES = {
    "handoff_to_notes_agent": "notes",
    "handoff_to_general_recall": "recall",
    "handoff_to_mcp_agent": "mcp",
}


def choose_agent(client, history):
    response = client.chat(
        [{"role": "system", "content": "Choose exactly one handoff tool: notes for saved notes, filesystem for files, recall for all other questions."}, *history],
        tools=HANDOFF_TOOLS,
    )
    calls = response.get("tool_calls") or []
    name = (calls[0].get("function") or {}).get("name") if calls else None
    return ROUTES.get(name, "recall")
