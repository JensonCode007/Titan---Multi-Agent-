from google.genai import types

#Declaration
save_note_declaration = types.FunctionDeclaration(
    name="save_note",
    description="Saves a new note or reminder for the user.",
    parameters={"type": "object", "properties": {
        "note": {"type": "string", "description": "The content of the note"}
    }, "required": ["note"]}
)

list_notes_declaration = types.FunctionDeclaration(
    name="list_notes",
    description="Lists all previously saved notes and reminders.",
    parameters={"type": "object", "properties": {}}
)

find_notes_by_content_declaration = types.FunctionDeclaration(
    name="find_notes_by_content",
    description="Finds notes matching a search term, so the user can choose which one to act on (e.g. delete).",
    parameters={
        "type": "object",
        "properties": {
            "search_term": {"type": "string", "description": "Text to search for within saved notes"}
        },
        "required": ["search_term"]
    }
)
delete_note_tool_declaration = types.FunctionDeclaration(
    name="delete_note_by_id",
    description="Deletes a note by an id specified by the user",
    parameters={
        "type": "object",
        "properties": {
            "note_id": {"type": "integer", "description": "Note_id to delete the corresponding note"}
        },
        "required": ["note_id"]
    }
)
#Function Declaration but for agent
handoff_recall_declaration = types.FunctionDeclaration(
    name="handoff_to_general_recall",
    description="Use this when the user is asking to recall, remember, or be reminded of something previously discussed, that isn't specifically about weather/stocks or saved notes.",
    parameters={"type": "object", "properties": {}}
)


handoff_mcp_declaration = types.FunctionDeclaration(
    name="handoff_to_mcp_agent",
    description="Use this when the user asks to edit, read or want to write to a file",
    parameters={"type": "object", "properties": {}}
)

handoff_notes = types.FunctionDeclaration(
    name="handoff_to_notes_agent",
    description="Use this when the user wants to save, list, search, or delete a personal note.",
    parameters={"type": "object", "properties": {}}
)

#Handoff tools with specific functions

save_note_tool = types.Tool(function_declarations=[save_note_declaration])
list_note_tool = types.Tool(function_declarations=[list_notes_declaration])
find_notes_tool= types.Tool(function_declarations=[find_notes_by_content_declaration])
delete_note_tool = types.Tool(function_declarations=[delete_note_tool_declaration])
notes_tool = types.Tool(function_declarations=[handoff_notes])

#Agent Handoff Tools for Planner to decide, won't perform any functions
mcp_tool = types.Tool(function_declarations=[handoff_mcp_declaration])
recall_tool = types.Tool(function_declarations=[handoff_recall_declaration])
