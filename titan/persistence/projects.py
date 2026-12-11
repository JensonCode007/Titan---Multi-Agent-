"""Project-scoped records for human-authored handovers."""


def create_project(conn, name):
    name = name.strip()
    if not name:
        raise ValueError("Project name cannot be empty.")
    with conn.cursor() as cur:
        cur.execute("INSERT INTO projects (name) VALUES (%s) RETURNING id, name", (name,))
        project = cur.fetchone()
    conn.commit()
    return project


def list_projects(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT id, name FROM projects ORDER BY id")
        return cur.fetchall()


def get_project(conn, project_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, name FROM projects WHERE id = %s", (project_id,))
        return cur.fetchone()


def add_entry(conn, project_id, kind, title, details, reference, session_id):
    title = title.strip()
    if not title:
        raise ValueError("The title cannot be empty.")
    if kind not in ("decision", "blocker", "next_step"):
        raise ValueError("Unknown project entry type.")
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO project_entries
                       (project_id, kind, title, details, reference, source_session_id)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                    (project_id, kind, title, details.strip(), reference.strip(), str(session_id)))
        entry_id = cur.fetchone()[0]
    conn.commit()
    return entry_id


def list_entries(conn, project_id):
    with conn.cursor() as cur:
        cur.execute("""SELECT id, kind, title, details, reference, status, created_at
                       FROM project_entries WHERE project_id = %s ORDER BY id""", (project_id,))
        return cur.fetchall()


def mark_done(conn, project_id, entry_id):
    with conn.cursor() as cur:
        cur.execute("""UPDATE project_entries SET status = 'done', completed_at = now()
                       WHERE id = %s AND project_id = %s AND kind IN ('blocker', 'next_step')
                       AND status = 'open' RETURNING id""", (entry_id, project_id))
        updated = cur.fetchone() is not None
    conn.commit()
    return updated
