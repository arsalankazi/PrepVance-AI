from functools import wraps
from flask import session, redirect, url_for, flash, request
from utils.helpers import api_error


def login_required(f):
    """
    Decorator to restrict access to authenticated students.
    Explicitly verifies role == 'student' (defense against role confusion).
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        user_id = session.get('student_id') or session.get('user_id')
        role = session.get('role')
        if not user_id or role != 'student':
            if request.is_json or request.path.startswith('/api/'):
                return api_error(message="Authentication required", status_code=401)
            flash("Please log in to access this page.", "warning")
            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function


def mentor_required(f):
    """
    Decorator to restrict access to authenticated mentors.
    Explicitly verifies role == 'mentor' and a mentor_user_id in session.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        mentor_user_id = session.get('mentor_user_id') or session.get('user_id')
        role = session.get('role')
        if not mentor_user_id or role != 'mentor':
            if request.is_json or request.path.startswith('/api/'):
                return api_error(message="Mentor access required", status_code=403)
            flash("Mentor access required.", "error")

            # Logged-in students → own dashboard
            if session.get('student_id') or role == 'student':
                return redirect(url_for('student.dashboard'))
            # Logged-in admins → admin dashboard
            if session.get('admin_id') or role == 'admin':
                return redirect(url_for('admin.dashboard'))

            return redirect(url_for('auth.login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """
    Decorator to restrict access to authenticated administrators.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        admin_id = session.get('admin_id')
        role = session.get('role')
        if not admin_id or role != 'admin':
            if request.is_json or request.path.startswith('/api/'):
                return api_error(message="Admin access required", status_code=403)
            flash("Administrator access required.", "error")

            if session.get('student_id') or session.get('user_id') or role == 'student':
                return redirect(url_for('student.dashboard'))

            return redirect(url_for('auth.admin_login', next=request.path))
        return f(*args, **kwargs)
    return decorated_function


def guest_required(f):
    """
    Decorator to prevent already logged-in users from viewing login/registration forms.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        role = session.get('role')
        if session.get('admin_id') or role == 'admin':
            return redirect(url_for('admin.dashboard'))
        if session.get('mentor_user_id') or role == 'mentor':
            return redirect(url_for('mentor.dashboard'))
        if session.get('student_id') or session.get('user_id') or role == 'student':
            return redirect(url_for('student.dashboard'))
        return f(*args, **kwargs)
    return decorated_function