import json
from pathlib import Path
from werkzeug.security import generate_password_hash, check_password_hash
from database.connection import get_db


class User:
    """
    User model — supports role='student' (default) and role='mentor'.
    Students have batch_id (nullable). Mentors have a mentor_profiles row.
    """

    def __init__(
        self,
        id=None,
        name=None,
        email=None,
        password_hash=None,
        created_at=None,
        resume_filename=None,
        resume_uploaded_at=None,
        extracted_skills=None,
        onboarding_completed=0,
        role='student',
        batch_id=None
    ):
        self.id = id
        self.name = name
        self.email = email.lower() if email else None
        self.password_hash = password_hash
        self.created_at = created_at
        self.resume_filename = resume_filename
        self.resume_uploaded_at = resume_uploaded_at
        self.extracted_skills = extracted_skills if isinstance(extracted_skills, list) else []
        self.onboarding_completed = int(onboarding_completed) if onboarding_completed is not None else 0
        self.role = (role or 'student').strip().lower()
        self.batch_id = int(batch_id) if batch_id is not None else None

    def set_password(self, password):
        """Generate and store password hash using Werkzeug."""
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        """Verify the password against stored password hash."""
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, password)

    def has_resume(self):
        return bool(self.resume_filename)

    def get_skills(self) -> list:
        return self.extracted_skills if self.extracted_skills else []

    def save_skills(self, skills_list: list) -> None:
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "UPDATE users SET extracted_skills = ? WHERE id = ?;",
            (json.dumps(skills_list), self.id)
        )
        db.commit()
        self.extracted_skills = skills_list

    def update_resume(self, filename):
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            UPDATE users 
            SET resume_filename = ?, resume_uploaded_at = CURRENT_TIMESTAMP 
            WHERE id = ?;
            """,
            (filename, self.id)
        )
        db.commit()
        refreshed = self.get_by_id(self.id)
        if refreshed:
            self.resume_filename = refreshed.resume_filename
            self.resume_uploaded_at = refreshed.resume_uploaded_at

    def delete_resume(self, upload_folder=None):
        if self.resume_filename and upload_folder:
            file_path = Path(upload_folder) / self.resume_filename
            if file_path.exists():
                try:
                    file_path.unlink()
                except OSError:
                    pass

        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            UPDATE users 
            SET resume_filename = NULL, resume_uploaded_at = NULL 
            WHERE id = ?;
            """,
            (self.id,)
        )
        db.commit()
        self.resume_filename = None
        self.resume_uploaded_at = None

    @classmethod
    def create(cls, name, email, password, role='student', batch_id=None):
        """
        Create and persist a new User. Default role='student'.
        """
        db = get_db()
        email_clean = email.strip().lower()
        password_hash = generate_password_hash(password)
        role_clean = (role or 'student').strip().lower()
        if role_clean not in ('student', 'mentor'):
            raise ValueError(f"Invalid role '{role}'.")

        cursor = db.cursor()
        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, role, batch_id)
            VALUES (?, ?, ?, ?, ?);
            """,
            (name.strip(), email_clean, password_hash, role_clean, batch_id)
        )
        db.commit()

        user_id = cursor.lastrowid
        if not user_id:
            raise RuntimeError("User INSERT did not return a row id.")
        created = cls.get_by_id(user_id)
        if not created:
            raise RuntimeError(f"User #{user_id} could not be read back after insert.")
        return created

    @classmethod
    def get_by_id(cls, user_id):
        if not user_id:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM users WHERE id = ?;", (user_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return cls._from_row(row)

    @classmethod
    def get_by_email(cls, email):
        if not email:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE LOWER(email) = LOWER(?);",
            (email.strip().lower(),)
        )
        row = cursor.fetchone()
        if not row:
            return None
        return cls._from_row(row)

    @classmethod
    def email_exists(cls, email):
        return cls.get_by_email(email) is not None

    @classmethod
    def count(cls):
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT COUNT(*) FROM users;")
        row = cursor.fetchone()
        return row[0] if row else 0

    @classmethod
    def get_all(cls, search=None):
        db = get_db()
        cursor = db.cursor()
        if search and search.strip():
            query_pattern = f"%{search.strip().lower()}%"
            cursor.execute(
                """
                SELECT * FROM users 
                WHERE name LIKE ? OR email LIKE ? 
                ORDER BY created_at DESC;
                """,
                (query_pattern, query_pattern)
            )
        else:
            cursor.execute("SELECT * FROM users ORDER BY created_at DESC;")

        rows = cursor.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_by_role(cls, role):
        if not role:
            return []
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "SELECT * FROM users WHERE role = ? ORDER BY created_at DESC;",
            (role.strip().lower(),)
        )
        rows = cursor.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def get_students_for_batches(cls, batch_ids):
        """Return student users whose batch_id is in the given list."""
        if not batch_ids:
            return []
        placeholders = ",".join("?" for _ in batch_ids)
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            f"SELECT * FROM users WHERE role = 'student' AND batch_id IN ({placeholders}) ORDER BY name ASC;",
            tuple(batch_ids)
        )
        rows = cursor.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def set_role(cls, user_id, role):
        if not user_id or not role:
            return False
        role_clean = role.strip().lower()
        if role_clean not in ('student', 'mentor'):
            raise ValueError(f"Invalid role '{role}'.")
        db = get_db()
        cursor = db.cursor()
        cursor.execute("UPDATE users SET role = ? WHERE id = ?;", (role_clean, user_id))
        db.commit()
        return True

    @classmethod
    def set_batch(cls, user_id, batch_id):
        if not user_id:
            return False
        db = get_db()
        cursor = db.cursor()
        cursor.execute("UPDATE users SET batch_id = ? WHERE id = ?;", (batch_id, user_id))
        db.commit()
        return True

    @classmethod
    def _from_row(cls, row):
        keys = row.keys() if hasattr(row, 'keys') else []

        raw_skills = row['extracted_skills'] if 'extracted_skills' in keys else None
        if raw_skills:
            try:
                skills = json.loads(raw_skills)
                skills = skills if isinstance(skills, list) else []
            except (json.JSONDecodeError, TypeError):
                skills = []
        else:
            skills = []

        return cls(
            id=row['id'],
            name=row['name'],
            email=row['email'],
            password_hash=row['password_hash'],
            created_at=row['created_at'],
            resume_filename=row['resume_filename'] if 'resume_filename' in keys else None,
            resume_uploaded_at=row['resume_uploaded_at'] if 'resume_uploaded_at' in keys else None,
            extracted_skills=skills,
            onboarding_completed=row['onboarding_completed'] if 'onboarding_completed' in keys else 0,
            role=row['role'] if 'role' in keys else 'student',
            batch_id=row['batch_id'] if 'batch_id' in keys else None
        )

    @classmethod
    def mark_onboarding_complete(cls, user_id):
        if not user_id:
            return False
        db = get_db()
        cursor = db.cursor()
        cursor.execute("UPDATE users SET onboarding_completed = 1 WHERE id = ?;", (user_id,))
        db.commit()
        return True

    @classmethod
    def reset_onboarding(cls, user_id):
        if not user_id:
            return False
        db = get_db()
        cursor = db.cursor()
        cursor.execute("UPDATE users SET onboarding_completed = 0 WHERE id = ?;", (user_id,))
        db.commit()
        return True

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "batch_id": self.batch_id,
            "has_resume": self.has_resume(),
            "resume_filename": self.resume_filename,
            "resume_uploaded_at": str(self.resume_uploaded_at) if self.resume_uploaded_at else None,
            "extracted_skills": self.get_skills(),
            "onboarding_completed": bool(self.onboarding_completed),
            "created_at": str(self.created_at) if self.created_at else None
        }