"""
models/mentor_profile.py

MentorProfile — 1:1 with users where role='mentor'. Holds mentor-specific metadata.
"""

from database.connection import get_db


class MentorProfile:
    def __init__(self, id=None, user_id=None, designation=None, department=None, created_at=None):
        self.id = id
        self.user_id = user_id
        self.designation = designation
        self.department = department
        self.created_at = created_at

    @classmethod
    def create(cls, user_id, designation=None, department=None):
        if not user_id:
            raise ValueError("user_id is required.")
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO mentor_profiles (user_id, designation, department) VALUES (?, ?, ?);",
            (user_id, designation, department)
        )
        db.commit()
        profile_id = cursor.lastrowid
        if not profile_id:
            raise RuntimeError("MentorProfile INSERT did not return a row id.")
        created = cls.get_by_id(profile_id)
        if not created:
            raise RuntimeError(f"MentorProfile #{profile_id} could not be read back.")
        return created

    @classmethod
    def get_by_id(cls, profile_id):
        if not profile_id:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM mentor_profiles WHERE id = ?;", (profile_id,))
        row = cursor.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_user_id(cls, user_id):
        if not user_id:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM mentor_profiles WHERE user_id = ?;", (user_id,))
        row = cursor.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_all(cls):
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM mentor_profiles ORDER BY created_at DESC;")
        rows = cursor.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def _from_row(cls, row):
        return cls(
            id=row['id'],
            user_id=row['user_id'],
            designation=row['designation'],
            department=row['department'],
            created_at=row['created_at']
        )

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'designation': self.designation,
            'department': self.department,
            'created_at': str(self.created_at) if self.created_at else None
        }