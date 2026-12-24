"""
models/mentor_batch_assignment.py

Links mentor_profiles to batches (many-to-many).
"""

from database.connection import get_db


class MentorBatchAssignment:
    def __init__(self, id=None, mentor_id=None, batch_id=None, assigned_at=None):
        self.id = id
        self.mentor_id = mentor_id
        self.batch_id = batch_id
        self.assigned_at = assigned_at

    @classmethod
    def create(cls, mentor_id, batch_id):
        if not mentor_id or not batch_id:
            raise ValueError("mentor_id and batch_id are required.")
        db = get_db()
        cursor = db.cursor()
        # Idempotent: check if already assigned
        cursor.execute(
            "SELECT id FROM mentor_batch_assignments WHERE mentor_id = ? AND batch_id = ?;",
            (mentor_id, batch_id)
        )
        existing = cursor.fetchone()
        if existing:
            return cls.get_by_id(existing['id'] if hasattr(existing, 'keys') else existing[0])
        cursor.execute(
            "INSERT INTO mentor_batch_assignments (mentor_id, batch_id) VALUES (?, ?);",
            (mentor_id, batch_id)
        )
        db.commit()
        assignment_id = cursor.lastrowid
        if not assignment_id:
            raise RuntimeError("Assignment INSERT did not return a row id.")
        return cls.get_by_id(assignment_id)

    @classmethod
    def get_by_id(cls, assignment_id):
        if not assignment_id:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM mentor_batch_assignments WHERE id = ?;", (assignment_id,))
        row = cursor.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_batch_ids_for_mentor(cls, mentor_user_id):
        """Given a mentor USER id (not profile id), return list of assigned batch ids."""
        if not mentor_user_id:
            return []
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            SELECT mba.batch_id
            FROM mentor_batch_assignments mba
            JOIN mentor_profiles mp ON mba.mentor_id = mp.id
            WHERE mp.user_id = ?;
            """,
            (mentor_user_id,)
        )
        rows = cursor.fetchall()
        return [row['batch_id'] if hasattr(row, 'keys') else row[0] for row in rows]

    @classmethod
    def mentor_has_batch(cls, mentor_user_id, batch_id):
        if not mentor_user_id or not batch_id:
            return False
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            """
            SELECT 1 FROM mentor_batch_assignments mba
            JOIN mentor_profiles mp ON mba.mentor_id = mp.id
            WHERE mp.user_id = ? AND mba.batch_id = ?;
            """,
            (mentor_user_id, batch_id)
        )
        return cursor.fetchone() is not None

    @classmethod
    def delete(cls, mentor_id, batch_id):
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "DELETE FROM mentor_batch_assignments WHERE mentor_id = ? AND batch_id = ?;",
            (mentor_id, batch_id)
        )
        db.commit()

    @classmethod
    def _from_row(cls, row):
        return cls(
            id=row['id'],
            mentor_id=row['mentor_id'],
            batch_id=row['batch_id'],
            assigned_at=row['assigned_at']
        )

    def to_dict(self):
        return {
            'id': self.id,
            'mentor_id': self.mentor_id,
            'batch_id': self.batch_id,
            'assigned_at': str(self.assigned_at) if self.assigned_at else None
        }