# Explicit allowlist: unknown MCP tools require approval, including tools with no annotations.
READ_ONLY_MCP_TOOLS = frozenset({
    "read_file", "read_text_file", "read_media_file", "read_multiple_files",
    "list_directory", "list_directory_with_sizes", "directory_tree",
    "search_files", "get_file_info", "list_allowed_directories",
})
READ_ONLY_NOTE_TOOLS = frozenset({"list_notes", "find_notes_by_content"})


def requires_approval(agent, tool_name):
    if agent == "notes":
        return tool_name not in READ_ONLY_NOTE_TOOLS
    # Even read operations can have effects on arbitrary servers: this allowlist
    # applies only to the explicitly configured official filesystem server.
    if agent == "mcp":
        return tool_name not in READ_ONLY_MCP_TOOLS
    return True
