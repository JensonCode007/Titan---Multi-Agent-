from google.genai import types
from titan.config import MODEL_NAME
from titan.tools.builtin_tools import notes_tool, recall_tool, mcp_tool

ROUTES = {
    "handoff_to_notes_agent": "notes",
    "handoff_to_general_recall": "recall",
    "handoff_to_mcp_agent": "mcp",
}


def choose_agent(client, history):
    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction="Choose exactly one handoff: notes for saved notes, filesystem for files, recall for all other questions.",
            tools=[notes_tool, recall_tool, mcp_tool],
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        ),
    )
    calls = response.function_calls or []
    return ROUTES.get(calls[0].name, "recall") if calls else "recall"
