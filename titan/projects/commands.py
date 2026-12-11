"""CLI commands for recording and reviewing project handover information."""
from titan.persistence.projects import add_entry, create_project, get_project, list_entries, list_projects, mark_done
from titan.projects.handover import format_handover, format_records


HELP = (
    "Project commands: /project new NAME, /project list, /project use ID, "
    "/decision TITLE, /blocker TITLE, /next TITLE, /done ID, /records, /handover"
)


def handle_project_command(prompt, conn, conversation, input_fn=None):
    input_fn = input if input_fn is None else input_fn
    parts = prompt.split(maxsplit=2)
    command = parts[0].lower()
    if command not in {"/project", "/decision", "/blocker", "/next", "/done", "/records", "/handover"}:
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

    if command == "/done":
        if len(parts) != 2 or not parts[1].isdigit() or int(parts[1]) < 1:
            print("Usage: /done ID")
        elif mark_done(conn, conversation.project_id, int(parts[1])):
            print(f"Marked [{parts[1]}] done.")
        else:
            print("No open blocker or next step with that ID in the selected project.")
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
