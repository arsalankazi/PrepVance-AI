from pathlib import Path
from flask import current_app
from database.connection import get_db, db

SCHEMA_FILE = Path(__file__).resolve().parent / 'schema.sql'


def init_db(app=None):
    """
    Initialize database tables for PostgreSQL or SQLite.
    Creates all necessary schemas, tables, and indexes.
    """
    if app:
        with app.app_context():
            _initialize_database()
    else:
        _initialize_database()


def _initialize_database():
    """Create tables using SQLAlchemy or raw SQLite script depending on engine."""
    uri = current_app.config.get('SQLALCHEMY_DATABASE_URI', '')
    is_testing = current_app.config.get('TESTING', False)
    db_path = current_app.config.get('DATABASE_PATH')

    is_sqlite = is_testing or uri.startswith('sqlite:') or 'sqlite' in uri or (not uri and db_path)

    if is_sqlite:
        _execute_sqlite_schema()
        _run_sqlite_migrations()
    else:
        # PostgreSQL / SQLAlchemy
        db.create_all()
        _run_postgres_migrations()
        _ensure_postgres_defaults()


def _run_postgres_migrations():
    """Safely apply column additions and indexes for existing PostgreSQL database tables."""
    statements = [
        # Mentor/batch tables first (users.batch_id FK targets batches)
        """CREATE TABLE IF NOT EXISTS batches (
            id SERIAL PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            department VARCHAR(255) DEFAULT NULL,
            year INTEGER DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );""",
        """CREATE TABLE IF NOT EXISTS mentor_profiles (
            id SERIAL PRIMARY KEY,
            user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            designation VARCHAR(255) DEFAULT NULL,
            department VARCHAR(255) DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );""",
        """CREATE TABLE IF NOT EXISTS mentor_batch_assignments (
            id SERIAL PRIMARY KEY,
            mentor_id INTEGER NOT NULL REFERENCES mentor_profiles(id) ON DELETE CASCADE,
            batch_id INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mentor_id, batch_id)
        );""",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS role VARCHAR(20) NOT NULL DEFAULT 'student';",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS batch_id INTEGER DEFAULT NULL REFERENCES batches(id) ON DELETE SET NULL;",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS resume_filename VARCHAR(255) DEFAULT NULL;",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS resume_uploaded_at TIMESTAMP DEFAULT NULL;",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS extracted_skills TEXT DEFAULT NULL;",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS onboarding_completed INTEGER NOT NULL DEFAULT 0;",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS session_type VARCHAR(30) NOT NULL DEFAULT 'full_interview';",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS interview_type VARCHAR(30) NOT NULL DEFAULT 'mixed';",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS total_questions INTEGER NOT NULL DEFAULT 8;",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS difficulty_level VARCHAR(30) NOT NULL DEFAULT 'medium';",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS avatar_mode VARCHAR(20) NOT NULL DEFAULT 'general';",
        "ALTER TABLE interview_sessions ADD COLUMN IF NOT EXISTS faculty_avatar VARCHAR(50) DEFAULT NULL;",
        "ALTER TABLE interview_reports ADD COLUMN IF NOT EXISTS introduction_feedback TEXT DEFAULT NULL;",
        "CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);",
        "CREATE INDEX IF NOT EXISTS idx_users_batch ON users(batch_id);",
        "CREATE INDEX IF NOT EXISTS idx_mentor_profiles_user ON mentor_profiles(user_id);",
        "CREATE INDEX IF NOT EXISTS idx_mentor_assign_mentor ON mentor_batch_assignments(mentor_id);",
        "CREATE INDEX IF NOT EXISTS idx_mentor_assign_batch ON mentor_batch_assignments(batch_id);",
        "CREATE INDEX IF NOT EXISTS idx_sessions_type ON interview_sessions(session_type);",
        "CREATE INDEX IF NOT EXISTS idx_sessions_interview_type ON interview_sessions(interview_type);",
        "CREATE INDEX IF NOT EXISTS idx_sessions_difficulty ON interview_sessions(difficulty_level);",
    ]
    try:
        conn = get_db()
        cursor = conn.cursor()
        for stmt in statements:
            try:
                cursor.execute(stmt)
                conn.commit()
            except Exception as stmt_err:
                conn.rollback()
                print(f"[PostgreSQL Migration Warning] Statement failed: {stmt[:80]} -> {stmt_err}")
    except Exception as e:
        print(f"[PostgreSQL Migration Error] Failed to run migrations: {e}")


def _ensure_postgres_defaults():
    """Ensure column defaults and nullability on PostgreSQL tables."""
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("ALTER TABLE users ALTER COLUMN onboarding_completed SET DEFAULT 0;")
        cursor.execute("ALTER TABLE users ALTER COLUMN role SET DEFAULT 'student';")
        cursor.execute("ALTER TABLE users ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE admins ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN status SET DEFAULT 'setup';")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN session_type SET DEFAULT 'full_interview';")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN interview_type SET DEFAULT 'mixed';")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN total_questions SET DEFAULT 8;")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN difficulty_level SET DEFAULT 'medium';")
        cursor.execute("ALTER TABLE interview_sessions ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE interview_messages ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN technical_score SET DEFAULT 0;")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN communication_score SET DEFAULT 0;")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN overall_score SET DEFAULT 0;")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN confidence_level SET DEFAULT 'Moderate';")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN strengths SET DEFAULT '[]';")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN weaknesses SET DEFAULT '[]';")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN suggestions SET DEFAULT '[]';")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN analysis_available SET DEFAULT 1;")
        cursor.execute("ALTER TABLE interview_reports ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE question_feedback ALTER COLUMN score SET DEFAULT 0;")
        cursor.execute("ALTER TABLE question_feedback ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE batches ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE mentor_profiles ALTER COLUMN created_at SET DEFAULT CURRENT_TIMESTAMP;")
        cursor.execute("ALTER TABLE mentor_batch_assignments ALTER COLUMN assigned_at SET DEFAULT CURRENT_TIMESTAMP;")
        conn.commit()
    except Exception:
        pass


def _execute_sqlite_schema():
    """Execute the schema SQL file against the current SQLite connection."""
    conn = get_db()
    with open(SCHEMA_FILE, mode='r', encoding='utf-8') as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)
    conn.commit()


def _sqlite_columns(cursor, table):
    """Return a set of column names for a SQLite table (handles Row/dict)."""
    cursor.execute(f"PRAGMA table_info({table});")
    rows = cursor.fetchall()
    cols = set()
    for row in rows:
        if isinstance(row, dict) or hasattr(row, 'keys'):
            try:
                cols.add(row['name'])
            except Exception:
                pass
        else:
            # PRAGMA table_info: (cid, name, type, notnull, dflt_value, pk)
            cols.add(row[1])
    return cols


def _run_sqlite_migrations():
    """Safely apply column additions and new tables for existing SQLite DBs."""
    conn = get_db()
    cursor = conn.cursor()

    # ---- users: existing + new columns ----
    user_cols = _sqlite_columns(cursor, 'users')
    if 'resume_filename' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN resume_filename TEXT DEFAULT NULL;")
    if 'resume_uploaded_at' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN resume_uploaded_at TIMESTAMP DEFAULT NULL;")
    if 'extracted_skills' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN extracted_skills TEXT DEFAULT NULL;")
    if 'onboarding_completed' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN onboarding_completed INTEGER NOT NULL DEFAULT 0;")
    if 'role' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'student';")
    if 'batch_id' not in user_cols:
        cursor.execute("ALTER TABLE users ADD COLUMN batch_id INTEGER DEFAULT NULL;")

    # ---- batches / mentor_profiles / mentor_batch_assignments ----
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS batches (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            name       TEXT    NOT NULL,
            department TEXT    DEFAULT NULL,
            year       INTEGER DEFAULT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mentor_profiles (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
            designation TEXT    DEFAULT NULL,
            department  TEXT    DEFAULT NULL,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS mentor_batch_assignments (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            mentor_id   INTEGER NOT NULL REFERENCES mentor_profiles(id) ON DELETE CASCADE,
            batch_id    INTEGER NOT NULL REFERENCES batches(id) ON DELETE CASCADE,
            assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(mentor_id, batch_id)
        );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_role ON users(role);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_batch ON users(batch_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_batches_name ON batches(name);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_mentor_profiles_user ON mentor_profiles(user_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_mentor_assign_mentor ON mentor_batch_assignments(mentor_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_mentor_assign_batch ON mentor_batch_assignments(batch_id);")

    # ---- interview_sessions ----
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS interview_sessions (
            id                 INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id            INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            interviewer_gender TEXT    NOT NULL CHECK(interviewer_gender IN ('male', 'female')),
            interviewer_name   TEXT    NOT NULL,
            job_role           TEXT    NOT NULL,
            status             TEXT    NOT NULL DEFAULT 'setup'
                                       CHECK(status IN ('setup', 'in_progress', 'completed')),
            session_type       TEXT    NOT NULL DEFAULT 'full_interview'
                                       CHECK(session_type IN ('full_interview', 'practice')),
            created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON interview_sessions(user_id);")

    session_cols = _sqlite_columns(cursor, 'interview_sessions')
    if 'session_type' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN session_type TEXT NOT NULL DEFAULT 'full_interview';")
    if 'interview_type' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN interview_type TEXT NOT NULL DEFAULT 'mixed';")
    if 'total_questions' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN total_questions INTEGER NOT NULL DEFAULT 8;")
    if 'difficulty_level' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN difficulty_level TEXT NOT NULL DEFAULT 'medium';")
    if 'avatar_mode' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN avatar_mode TEXT NOT NULL DEFAULT 'general';")
    if 'faculty_avatar' not in session_cols:
        cursor.execute("ALTER TABLE interview_sessions ADD COLUMN faculty_avatar TEXT DEFAULT NULL;")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_type ON interview_sessions(session_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_interview_type ON interview_sessions(interview_type);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_sessions_difficulty ON interview_sessions(difficulty_level);")

    # ---- interview_messages ----
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS interview_messages (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id   INTEGER NOT NULL REFERENCES interview_sessions(id) ON DELETE CASCADE,
            sender       TEXT    NOT NULL CHECK(sender IN ('ai', 'student')),
            message_text TEXT    NOT NULL,
            created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON interview_messages(session_id);")

    # ---- interview_reports ----
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS interview_reports (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id          INTEGER NOT NULL REFERENCES interview_sessions(id) ON DELETE CASCADE,
            technical_score     INTEGER NOT NULL DEFAULT 0,
            communication_score INTEGER NOT NULL DEFAULT 0,
            overall_score       INTEGER NOT NULL DEFAULT 0,
            confidence_level    TEXT    NOT NULL DEFAULT 'Moderate',
            strengths           TEXT    NOT NULL DEFAULT '[]',
            weaknesses          TEXT    NOT NULL DEFAULT '[]',
            suggestions         TEXT    NOT NULL DEFAULT '[]',
            analysis_available  INTEGER NOT NULL DEFAULT 1,
            introduction_feedback TEXT   DEFAULT NULL,
            created_at          TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_reports_session ON interview_reports(session_id);")

    report_cols = _sqlite_columns(cursor, 'interview_reports')
    if 'introduction_feedback' not in report_cols:
        cursor.execute("ALTER TABLE interview_reports ADD COLUMN introduction_feedback TEXT DEFAULT NULL;")

    # ---- question_feedback ----
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS question_feedback (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id     INTEGER NOT NULL REFERENCES interview_sessions(id) ON DELETE CASCADE,
            question_text  TEXT    NOT NULL,
            student_answer TEXT    NOT NULL,
            ideal_answer   TEXT    NOT NULL,
            feedback_text  TEXT    NOT NULL,
            topic          TEXT    NOT NULL,
            score          INTEGER NOT NULL DEFAULT 0,
            created_at     TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_qfeedback_session ON question_feedback(session_id);")
    cursor.execute("CREATE INDEX IF NOT EXISTS idx_qfeedback_topic ON question_feedback(topic);")

    conn.commit()
    print("[SQLite Migration] SQLite migrations applied successfully.")


if __name__ == '__main__':
    import sys
    import os
    root_dir = str(Path(__file__).resolve().parent.parent)
    if root_dir not in sys.path:
        sys.path.insert(0, root_dir)
    from app import create_app

    env_config = os.environ.get('FLASK_CONFIG', 'development')
    app = create_app(env_config)
    with app.app_context():
        print(f"Running database initialization and migrations for config '{env_config}'...")
        init_db()
        print("Database schema and migrations completed successfully.")