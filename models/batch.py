"""
models/batch.py

Batch model for grouping students (e.g. "MCA 2026", "BCA Third Year").
"""

from database.connection import get_db


class Batch:
    def __init__(self, id=None, name=None, department=None, year=None, created_at=None):
        self.id = id
        self.name = name
        self.department = department
        self.year = year
        self.created_at = created_at

    @classmethod
    def create(cls, name, department=None, year=None):
        if not name or not name.strip():
            raise ValueError("Batch name is required.")
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "INSERT INTO batches (name, department, year) VALUES (?, ?, ?);",
            (name.strip(), department.strip() if department else None, year)
        )
        db.commit()
        batch_id = cursor.lastrowid
        if not batch_id:
            raise RuntimeError("Batch INSERT did not return a row id.")
        created = cls.get_by_id(batch_id)
        if not created:
            raise RuntimeError(f"Batch #{batch_id} could not be read back.")
        return created

    @classmethod
    def get_by_id(cls, batch_id):
        if not batch_id:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM batches WHERE id = ?;", (batch_id,))
        row = cursor.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_by_name(cls, name):
        if not name:
            return None
        db = get_db()
        cursor = db.cursor()
        cursor.execute(
            "SELECT * FROM batches WHERE LOWER(name) = LOWER(?);",
            (name.strip(),)
        )
        row = cursor.fetchone()
        return cls._from_row(row) if row else None

    @classmethod
    def get_all(cls):
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT * FROM batches ORDER BY name ASC;")
        rows = cursor.fetchall()
        return [cls._from_row(row) for row in rows]

    @classmethod
    def count(cls):
        db = get_db()
        cursor = db.cursor()
        cursor.execute("SELECT COUNT(*) FROM batches;")
        row = cursor.fetchone()
        return row[0] if row else 0

    @classmethod
    def _from_row(cls, row):
        return cls(
            id=row['id'],
            name=row['name'],
            department=row['department'],
            year=row['year'],
            created_at=row['created_at']
        )

    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'department': self.department,
            'year': self.year,
            'created_at': str(self.created_at) if self.created_at else None
        }