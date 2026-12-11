import psycopg2


def create_main_connection(database_url):
    return psycopg2.connect(database_url)


def create_memory_connection(database_url):
    return psycopg2.connect(database_url)


def initialize_main(conn):
    try:
        _initialize_main(conn)
    except psycopg2.errors.LockNotAvailable as exc:
        conn.rollback()
        raise RuntimeError("Database update is blocked. Close other Titan sessions and retry.") from exc


def _initialize_main(conn):
    with conn.cursor() as cur:
        cur.execute("SET LOCAL lock_timeout = '5s'")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS conversation_turns (
                session_id UUID NOT NULL, turn_number INTEGER NOT NULL,
                role TEXT NOT NULL, content JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                PRIMARY KEY (session_id, turn_number)
            );
            CREATE TABLE IF NOT EXISTS notes (
                id BIGSERIAL PRIMARY KEY, content TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS activity_events (
                id BIGSERIAL PRIMARY KEY, session_id UUID NOT NULL,
                event_type TEXT NOT NULL, details JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS projects (
                id BIGSERIAL PRIMARY KEY, name TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
            CREATE TABLE IF NOT EXISTS project_sources (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                filename TEXT NOT NULL, original_path TEXT NOT NULL, content TEXT NOT NULL,
                sha256 TEXT NOT NULL, source_session_id UUID NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                UNIQUE (project_id, id)
            );
            CREATE TABLE IF NOT EXISTS project_entries (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                kind TEXT NOT NULL CHECK (kind IN ('decision', 'blocker', 'next_step')),
                title TEXT NOT NULL, details TEXT NOT NULL DEFAULT '',
                reference TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'done')),
                source_session_id UUID NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
                completed_at TIMESTAMPTZ
            );
            CREATE INDEX IF NOT EXISTS project_entries_project_id_idx ON project_entries(project_id, id);
            ALTER TABLE project_entries ADD COLUMN IF NOT EXISTS source_id BIGINT;
            DO $$ BEGIN
                IF NOT EXISTS (SELECT 1 FROM pg_constraint
                               WHERE conname = 'project_entries_source_scope_fk'
                               AND conrelid = 'project_entries'::regclass) THEN
                    ALTER TABLE project_entries ADD CONSTRAINT project_entries_source_scope_fk
                        FOREIGN KEY (project_id, source_id) REFERENCES project_sources(project_id, id);
                END IF;
            END $$;
            CREATE TABLE IF NOT EXISTS project_entry_revisions (
                id BIGSERIAL PRIMARY KEY,
                entry_id BIGINT NOT NULL REFERENCES project_entries(id) ON DELETE CASCADE,
                before_state JSONB NOT NULL, after_state JSONB NOT NULL,
                session_id UUID NOT NULL, changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
        """)
    conn.commit()


def initialize_memory(conn):
    with conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        cur.execute("""
            CREATE TABLE IF NOT EXISTS memory_facts (
                id BIGSERIAL PRIMARY KEY, content TEXT NOT NULL,
                embedding vector(768) NOT NULL, source_agent TEXT NOT NULL,
                source_session_id UUID, embedding_model TEXT,
                created_at TIMESTAMPTZ NOT NULL DEFAULT now()
            )
        """)
        # Existing installations may predate provenance and model tracking.
        cur.execute("ALTER TABLE memory_facts ADD COLUMN IF NOT EXISTS source_session_id UUID")
        cur.execute("ALTER TABLE memory_facts ADD COLUMN IF NOT EXISTS embedding_model TEXT")
    conn.commit()
