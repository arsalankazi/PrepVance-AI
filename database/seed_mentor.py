"""
database/seed_mentor.py

Idempotent CLI to seed a mentor user + profile + batch + assignment,
and optionally assign existing students to that batch by email.

Password is NEVER hardcoded and never logged.
Resolution order for password:
  1. INITIAL_MENTOR_PASSWORD env var
  2. Interactive getpass() prompt
  3. --password-stdin reads one line from stdin
  4. Fail with RuntimeError
"""

import os
import sys
import getpass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from database.schema import init_db
from models.user import User
from models.mentor_profile import MentorProfile
from models.batch import Batch
from models.mentor_batch_assignment import MentorBatchAssignment


def _resolve_password():
    env_pw = os.environ.get('INITIAL_MENTOR_PASSWORD')
    if env_pw and env_pw.strip():
        return env_pw
    if sys.stdin and not sys.stdin.isatty():
        line = sys.stdin.readline().strip()
        if line:
            return line
    pw = getpass.getpass("Mentor password: ")
    if pw and pw.strip():
        return pw
    raise RuntimeError(
        "Mentor password is required. Set INITIAL_MENTOR_PASSWORD, pipe via stdin, "
        "or run interactively (getpass). No default password is used."
    )


def seed_mentor(email, name='Mentor', designation=None, department=None,
                batch_name='Default Batch', batch_department=None, batch_year=None,
                reset_password=False, assign_student_emails=None):
    email_clean = (email or '').strip().lower()
    if not email_clean:
        raise RuntimeError("Mentor email is required.")

    app = create_app('development')
    with app.app_context():
        init_db()

        # 1. Mentor user (role='mentor')
        mentor_user = User.get_by_email(email_clean)
        if mentor_user:
            if mentor_user.role != 'mentor':
                User.set_role(mentor_user.id, 'mentor')
                mentor_user = User.get_by_id(mentor_user.id)
            if reset_password:
                pw = _resolve_password()
                mentor_user.set_password(pw)
                db = __import__('database.connection', fromlist=['get_db']).get_db()
                db.cursor().execute("UPDATE users SET password_hash = ? WHERE id = ?;",
                                    (mentor_user.password_hash, mentor_user.id))
                db.commit()
                print("[INFO] Mentor password updated.")
            print(f"[INFO] Mentor user already exists: {mentor_user.email} (id {mentor_user.id})")
        else:
            pw = _resolve_password()
            mentor_user = User.create(name=name, email=email_clean, password=pw, role='mentor')
            print(f"[SUCCESS] Mentor user created: {mentor_user.email} (id {mentor_user.id})")

        # 2. Mentor profile (1:1)
        profile = MentorProfile.get_by_user_id(mentor_user.id)
        if not profile:
            profile = MentorProfile.create(user_id=mentor_user.id, designation=designation, department=department)
            print(f"[SUCCESS] Mentor profile created (id {profile.id})")
        else:
            print(f"[INFO] Mentor profile already exists (id {profile.id})")

        # 3. Batch
        batch = Batch.get_by_name(batch_name)
        if not batch:
            batch = Batch.create(name=batch_name, department=batch_department, year=batch_year)
            print(f"[SUCCESS] Batch created: {batch.name} (id {batch.id})")
        else:
            print(f"[INFO] Batch already exists: {batch.name} (id {batch.id})")

        # 4. Assignment (idempotent)
        existing_assign = MentorBatchAssignment.mentor_has_batch(mentor_user.id, batch.id)
        if not existing_assign:
            MentorBatchAssignment.create(mentor_id=profile.id, batch_id=batch.id)
            print(f"[SUCCESS] Assignment created: mentor {mentor_user.email} -> batch {batch.name}")
        else:
            print(f"[INFO] Assignment already exists.")

        # 5. Optional student assignment by email
        if assign_student_emails:
            assigned, skipped, missing = 0, 0, 0
            for semail in assign_student_emails:
                semail_clean = (semail or '').strip().lower()
                if not semail_clean:
                    continue
                student = User.get_by_email(semail_clean)
                if not student:
                    print(f"[WARN] Student not found: {semail_clean}")
                    missing += 1
                    continue
                if student.role != 'student':
                    print(f"[WARN] Not a student role: {semail_clean} (role={student.role})")
                    skipped += 1
                    continue
                if student.batch_id == batch.id:
                    skipped += 1
                    continue
                User.set_batch(student.id, batch.id)
                assigned += 1
            print(f"[SUMMARY] Students assigned: {assigned}, skipped: {skipped}, missing: {missing}")


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='Seed a mentor + batch (idempotent).')
    parser.add_argument('--email', required=False, default=os.environ.get('INITIAL_MENTOR_EMAIL'))
    parser.add_argument('--name', default='Mentor')
    parser.add_argument('--designation', default=None)
    parser.add_argument('--department', default=None)
    parser.add_argument('--batch-name', default='Default Batch')
    parser.add_argument('--batch-department', default=None)
    parser.add_argument('--batch-year', type=int, default=None)
    parser.add_argument('--reset-password', action='store_true')
    parser.add_argument('--assign-students-email', default=os.environ.get('SEED_MENTOR_STUDENT_EMAILS', ''))
    args = parser.parse_args()

    if not args.email:
        raise SystemExit("--email or INITIAL_MENTOR_EMAIL is required.")

    emails = [e.strip() for e in args.assign_students_email.split(',') if e.strip()]

    seed_mentor(
        email=args.email, name=args.name,
        designation=args.designation, department=args.department,
        batch_name=args.batch_name, batch_department=args.batch_department,
        batch_year=args.batch_year, reset_password=args.reset_password,
        assign_student_emails=emails
    )