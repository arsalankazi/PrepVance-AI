import os
import sys
from pathlib import Path

# Add project root to sys.path if run directly
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app
from database.schema import init_db
from models.admin import Admin


def seed_admin(name="Super Admin", email=None, password=None):
    """
    Seed an initial administrator account if one does not already exist.

    Credentials resolution order:
      1. INITIAL_ADMIN_EMAIL / INITIAL_ADMIN_PASSWORD / INITIAL_ADMIN_NAME env vars
      2. Explicit function arguments (email, password, name)
      3. Fail — NO insecure default password is used.
    """
    admin_email = os.environ.get('INITIAL_ADMIN_EMAIL') or email
    admin_pass  = os.environ.get('INITIAL_ADMIN_PASSWORD') or password
    admin_name  = os.environ.get('INITIAL_ADMIN_NAME') or name

    if not admin_email or not admin_email.strip():
        raise RuntimeError(
            "Admin email is required. Provide --email or set INITIAL_ADMIN_EMAIL."
        )
    if not admin_pass or not admin_pass.strip():
        raise RuntimeError(
            "Admin password is required. Provide --password or set INITIAL_ADMIN_PASSWORD. "
            "No default password is used for security reasons."
        )

    admin_email = admin_email.strip().lower()
    admin_name = (admin_name or "Super Admin").strip()

    app = create_app('development')
    with app.app_context():
        init_db()

        existing_admin = Admin.get_by_email(admin_email)
        if existing_admin:
            print(f"[INFO] Admin account already exists: {admin_email} (ID: {existing_admin.id})")
            return existing_admin

        new_admin = Admin.create(name=admin_name, email=admin_email, password=admin_pass)
        print(f"[SUCCESS] Admin account created successfully!")
        print(f"  Name:  {new_admin.name}")
        print(f"  Email: {new_admin.email}")
        print(f"  ID:    {new_admin.id}")
        return new_admin


if __name__ == '__main__':
    seed_admin()