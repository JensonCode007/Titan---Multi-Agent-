"""Project-scoped records for human-authored handovers."""
from psycopg2.extras import Json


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
        result = cur.fetchall()
    conn.commit()
    return result


def get_project(conn, project_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, name FROM projects WHERE id = %s", (project_id,))
        result = cur.fetchone()
    conn.commit()
    return result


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
        cur.execute("""SELECT e.id, e.kind, e.title, e.details, e.reference, e.status, e.created_at,
                              s.id, s.filename, s.sha256
                       FROM project_entries e LEFT JOIN project_sources s
                       ON s.id = e.source_id AND s.project_id = e.project_id
                       WHERE e.project_id = %s ORDER BY e.id""", (project_id,))
        result = cur.fetchall()
    conn.commit()
    return result


def get_entry(conn, project_id, entry_id):
    with conn.cursor() as cur:
        cur.execute("SELECT title, details, reference, source_id FROM project_entries WHERE project_id = %s AND id = %s",
                    (project_id, entry_id))
        row = cur.fetchone()
    conn.commit()
    return dict(zip(("title", "details", "reference", "source_id"), row)) if row else None


def update_entry(conn, project_id, entry_id, changes, session_id, expected=None):
    """Apply an edit and its audit record together; reject stale interactive edits."""
    allowed = {"title", "details", "reference", "source_id"}
    if set(changes) - allowed:
        raise ValueError("Unsupported record field.")
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT title, details, reference, source_id FROM project_entries WHERE project_id = %s AND id = %s FOR UPDATE",
                        (project_id, entry_id))
            row = cur.fetchone()
            if not row:
                conn.commit()
                return None
            before = dict(zip(("title", "details", "reference", "source_id"), row))
            if expected is not None and before != expected:
                raise ValueError("Record changed while you were editing; retry with the latest version.")
            after = before | changes
            if not isinstance(after["title"], str) or not after["title"].strip():
                raise ValueError("The title cannot be empty.")
            if after["source_id"] is not None:
                cur.execute("SELECT 1 FROM project_sources WHERE project_id = %s AND id = %s", (project_id, after["source_id"]))
                if not cur.fetchone():
                    raise ValueError("Source not found in the selected project.")
            if before == after:
                conn.commit()
                return False
            cur.execute("""UPDATE project_entries SET title = %s, details = %s, reference = %s, source_id = %s
                           WHERE project_id = %s AND id = %s""",
                        (after["title"], after["details"], after["reference"], after["source_id"], project_id, entry_id))
            cur.execute("""INSERT INTO project_entry_revisions (entry_id, before_state, after_state, session_id)
                           VALUES (%s, %s, %s, %s)""", (entry_id, Json(before), Json(after), str(session_id)))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise


def entry_history(conn, project_id, entry_id):
    with conn.cursor() as cur:
        cur.execute("""SELECT r.changed_at, r.session_id, r.before_state, r.after_state
                       FROM project_entry_revisions r JOIN project_entries e ON e.id = r.entry_id
                       WHERE e.project_id = %s AND e.id = %s ORDER BY r.id""", (project_id, entry_id))
        result = cur.fetchall()
    conn.commit()
    return result


def add_source(conn, project_id, snapshot, session_id):
    filename, original_path, content, digest = snapshot
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO project_sources
                       (project_id, filename, original_path, content, sha256, source_session_id)
                       VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
                    (project_id, filename, original_path, content, digest, str(session_id)))
        source_id = cur.fetchone()[0]
    conn.commit()
    return source_id


def list_sources(conn, project_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, filename, sha256, created_at FROM project_sources WHERE project_id = %s ORDER BY id", (project_id,))
        result = cur.fetchall()
    conn.commit()
    return result


def get_source(conn, project_id, source_id):
    with conn.cursor() as cur:
        cur.execute("SELECT id, filename, original_path, content, sha256, created_at FROM project_sources WHERE project_id = %s AND id = %s",
                    (project_id, source_id))
        result = cur.fetchone()
    conn.commit()
    return result


def set_status(conn, project_id, entry_id, status, session_id):
    if status not in ("open", "done"):
        raise ValueError("Unknown status.")
    try:
        with conn.cursor() as cur:
            cur.execute("""SELECT status FROM project_entries WHERE id = %s AND project_id = %s
                           AND kind IN ('blocker', 'next_step') FOR UPDATE""", (entry_id, project_id))
            row = cur.fetchone()
            if row is None or row[0] == status:
                conn.commit()
                return False
            cur.execute("""UPDATE project_entries SET status = %s,
                           completed_at = CASE WHEN %s = 'done' THEN now() ELSE NULL END
                           WHERE id = %s AND project_id = %s""", (status, status, entry_id, project_id))
            cur.execute("""INSERT INTO project_entry_revisions (entry_id, before_state, after_state, session_id)
                           VALUES (%s, %s, %s, %s)""",
                        (entry_id, Json({"status": row[0]}), Json({"status": status}), str(session_id)))
        conn.commit()
        return True
    except Exception:
        conn.rollback()
        raise
