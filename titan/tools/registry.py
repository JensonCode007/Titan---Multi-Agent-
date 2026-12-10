from titan.persistence import repositories

NOTE_TOOLS = {
    "save_note": repositories.save_notes,
    "list_notes": repositories.reload_notes,
    "find_notes_by_content": repositories.find_notes_by_content,
    "delete_note_by_id": repositories.delete_note_by_id,
}
