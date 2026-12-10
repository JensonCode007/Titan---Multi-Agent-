def tool(name, description, properties=None, required=None):
    schema = {"type": "object", "properties": properties or {}}
    if required:
        schema["required"] = required
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


NOTE_TOOLS = [
    tool("save_note", "Save a new note.", {"note": {"type": "string", "description": "Text to save"}}, ["note"]),
    tool("list_notes", "List saved notes."),
    tool("find_notes_by_content", "Search notes by text.", {"search_term": {"type": "string"}}, ["search_term"]),
    tool("delete_note_by_id", "Delete the note with the given ID.", {"note_id": {"type": "integer"}}, ["note_id"]),
]

HANDOFF_TOOLS = [
    tool("handoff_to_notes_agent", "Handle saving, listing, searching or deleting notes."),
    tool("handoff_to_mcp_agent", "Handle reading or modifying files in the configured sandbox."),
    tool("handoff_to_general_recall", "Answer general questions using the conversation."),
]
