"""CLI commands for recording and reviewing project handover information."""
import json
from titan.persistence.projects import (add_entry, add_source, create_project, entry_history, get_entry, get_project,
                                        get_source, list_entries, list_projects, list_sources, set_status, update_entry)
from titan.projects.handover import format_handover, format_records
from titan.projects.sources import read_source


HELP = (
    "Project commands: /project new NAME, /project list, /project use ID, "
    "/decision TITLE, /blocker TITLE, /next TITLE, /done ID, /reopen ID, /records, /handover\n"
    "Sources and edits: /source add PATH, /source list, /source show ID, "
    "/edit ID, /history ID, /link ENTRY_ID SOURCE_ID, /unlink ENTRY_ID"
)


def handle_project_command(prompt, conn, conversation, input_fn=None):
    input_fn = input if input_fn is None else input_fn
    parts = prompt.split(maxsplit=2)
    command = parts[0].lower()
    if command not in {"/project", "/decision", "/blocker", "/next", "/done", "/reopen", "/records", "/handover", "/source", "/edit", "/history", "/link", "/unlink"}:
        return False

    if command == "/project":
        if len(parts) == 2 and parts[1].lower() == "list":
            projects = list_projects(conn)
            if not projects:
                print("No projects yet. Create one with /project new NAME.")
            for project_id, name in projects:
                selected = " (selected)" if conversation.project_id == project_id else ""
                print(f"[{project_id}] {name}{selected}")
        elif len(parts) == 3 and parts[1].lower() == "new" and parts[2].strip():
            project_id, name = create_project(conn, parts[2])
            conversation.project_id = project_id
            print(f"Created and selected project [{project_id}] {name}.")
        elif len(parts) == 3 and parts[1].lower() == "use" and parts[2].isdigit() and int(parts[2]) > 0:
            project = get_project(conn, int(parts[2]))
            if project:
                conversation.project_id = project[0]
                print(f"Selected project [{project[0]}] {project[1]}.")
            else:
                print("Project not found; selection unchanged.")
        else:
            print("Usage: /project new NAME | /project list | /project use ID")
        return True

    if conversation.project_id is None:
        print("Select a project first with /project new NAME or /project use ID.")
        return True

    if command == "/source":
        if len(parts) == 3 and parts[1].lower() == "add":
            snapshot = read_source(parts[2])
            source_id = add_source(conn, conversation.project_id, snapshot, conversation.session_id)
            print(f"Imported source [{source_id}] {snapshot[0]} | SHA-256 {snapshot[3]}.")
        elif len(parts) == 2 and parts[1].lower() == "list":
            sources = list_sources(conn, conversation.project_id)
            if not sources:
                print("No sources in this project.")
            for source_id, filename, digest, created in sources:
                print(f"[{source_id}] {filename} | SHA-256 {digest} | {created.isoformat()}")
        elif len(parts) == 3 and parts[1].lower() == "show" and parts[2].isdigit() and int(parts[2]) > 0:
            source = get_source(conn, conversation.project_id, int(parts[2]))
            if source is None:
                print("Source not found in the selected project.")
            else:
                source_id, filename, path, content, digest, created = source
                print(f"Source [{source_id}] {filename} | {path} | SHA-256 {digest} | {created.isoformat()}\n{content}")
        else:
            print("Usage: /source add PATH | /source list | /source show ID")
        return True

    if command in {"/edit", "/history", "/link", "/unlink"}:
        valid = (len(parts) == (3 if command == "/link" else 2)
                 and parts[1].isdigit() and int(parts[1]) > 0
                 and (command != "/link" or (parts[2].isdigit() and int(parts[2]) > 0)))
        if not valid:
            print("Usage: /edit ID | /history ID | /link ENTRY_ID SOURCE_ID | /unlink ENTRY_ID")
            return True
        entry_id = int(parts[1])
        entry = get_entry(conn, conversation.project_id, entry_id)
        if entry is None:
            print("Record not found in the selected project.")
            return True
        if command == "/history":
            history = entry_history(conn, conversation.project_id, entry_id)
            if not history:
                print("No edits recorded for this entry.")
            for changed, session_id, before, after in history:
                print(f"{changed.isoformat()} | session {session_id}\n  Before: {json.dumps(before, ensure_ascii=False)}\n  After:  {json.dumps(after, ensure_ascii=False)}")
            return True
        if command in {"/link", "/unlink"}:
            changes = {"source_id": int(parts[2]) if command == "/link" else None}
        else:
            print("Enter a replacement; leave blank to keep the current value. Use :clear to clear context or reference.")
            changes = {}
            for key, label in (("title", "Title"), ("details", "Context"), ("reference", "Reference")):
                print(f"Current {label.lower()}: {entry[key] or '(empty)'}")
                value = input_fn(f"New {label.lower()}: ").strip()
                if value:
                    if value == ":clear":
                        if key == "title":
                            print("Title cannot be cleared; no changes made.")
                            return True
                        value = ""
                    changes[key] = value
        updated = update_entry(conn, conversation.project_id, entry_id, changes, conversation.session_id, expected=entry)
        print("Record updated; its previous version was saved." if updated else
              "Record not found in the selected project." if updated is None else "No changes made.")
        return True

    if command in {"/decision", "/blocker", "/next"}:
        title = prompt.split(maxsplit=1)
        if len(title) != 2 or not title[1].strip():
            print(f"Usage: {command} TITLE")
            return True
        kind = {"/decision": "decision", "/blocker": "blocker", "/next": "next_step"}[command]
        details = input_fn("Context or rationale (optional): ").strip()
        reference = input_fn("Reference, such as a document or link (optional; not verified): ").strip()
        entry_id = add_entry(conn, conversation.project_id, kind, title[1], details, reference, conversation.session_id)
        print(f"Recorded {kind.replace('_', ' ')} [{entry_id}].")
        return True

    if command in {"/done", "/reopen"}:
        if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < 1:
            print(f"Usage: {command} ID")
        elif set_status(conn, conversation.project_id, int(parts[1]), "done" if command == "/done" else "open", conversation.session_id):
            print(f"Marked [{parts[1]}] {'done' if command == '/done' else 'open'}.")
        else:
            print("No matching blocker or next step with the required status in the selected project.")
        return True

    if len(parts) != 1:
        print(f"Usage: {command}")
        return True
    project = get_project(conn, conversation.project_id)
    if project is None:
        print("Selected project no longer exists. Choose another project.")
        conversation.project_id = None
        return True
    entries = list_entries(conn, conversation.project_id)
    print(format_records(project, entries) if command == "/records" else format_handover(project, entries))
    return True
