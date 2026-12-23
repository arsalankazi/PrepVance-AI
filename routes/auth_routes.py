from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from models.user import User
from models.admin import Admin
from utils.validators import validate_registration, validate_login
from utils.decorators import guest_required
from utils.extensions import limiter   # instead of utils.helpers


auth_bp = Blueprint('auth', __name__, url_prefix='/auth')


def _is_safe_redirect_target(target):
    """
    Return True only for same-origin relative paths.

    Blocks:
      - Protocol-relative URLs like //evil.com
      - Backslash tricks like /\\evil.com or /foo\\bar
      - Absolute URLs (http://..., https://...)
      - Empty / non-string values
    """
    if not target or not isinstance(target, str):
        return False
    target = target.strip()
    if not target.startswith('/'):
        return False
    if target.startswith('//'):
        return False
    if '\\' in target:
        return False
    return True


# ---------------------------------------------------------
# Student Authentication Routes
# ---------------------------------------------------------

@auth_bp.route('/register', methods=['GET', 'POST'])
@guest_required
@limiter.limit("10 per minute")
def register():
    """
    Student registration endpoint.
    GET: Displays the registration form.
    POST: Validates input, creates a new user, and initializes student session.
    """
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        is_valid, error_msg = validate_registration(name, email, password, confirm_password)
        if not is_valid:
            flash(error_msg, 'error')
            return render_template('auth/register.html', name=name, email=email), 400

        try:
            user = User.create(name=name, email=email, password=password)
            # Establish student session
            session.clear()
            session['student_id'] = user.id
            session['user_id'] = user.id
            session['user_name'] = user.name
            session['user_email'] = user.email
            session['role'] = 'student'

            flash(f"Account created successfully! Welcome to PrepVance AI, {user.name}.", 'success')
            return redirect(url_for('student.dashboard'))
        except Exception as e:
            # Log the real error server-side; show a generic message to the user.
            try:
                from flask import current_app
                current_app.logger.error(f"[Register] User creation failed: {e}")
            except Exception:
                pass
            flash("Registration failed. Please try again.", 'error')
            return render_template('auth/register.html', name=name, email=email), 500

    return render_template('auth/register.html')


@auth_bp.route('/login', methods=['GET', 'POST'])
@guest_required
@limiter.limit("10 per minute")
def login():
    """
    Student login endpoint.
    GET: Displays student login form.
    POST: Authenticates credentials and starts session.
    """
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        next_page = request.args.get('next') or request.form.get('next')

        is_valid, error_msg = validate_login(email, password)
        if not is_valid:
            flash(error_msg, 'error')
            return render_template('auth/login.html', email=email), 400

        user = User.get_by_email(email)
        if not user or not user.check_password(password):
            flash("Invalid email or password.", 'error')
            return render_template('auth/login.html', email=email), 401

        # Establish student session
        session.clear()
        session['student_id'] = user.id
        session['user_id'] = user.id
        session['user_name'] = user.name
        session['user_email'] = user.email
        session['role'] = 'student'

        flash(f"Welcome back, {user.name}!", 'success')

        # Prevent open redirect vulnerabilities (strict same-origin check)
        if _is_safe_redirect_target(next_page):
            return redirect(next_page)
        return redirect(url_for('student.dashboard'))

    return render_template('auth/login.html')


@auth_bp.route('/logout', methods=['GET', 'POST'])
def logout():
    """
    Student logout endpoint. Clears session and redirects to login.
    """
    session.clear()
    flash("You have been successfully logged out.", 'info')
    return redirect(url_for('auth.login'))


# ---------------------------------------------------------
# Administrator Authentication Routes
# ---------------------------------------------------------

@auth_bp.route('/admin/login', methods=['GET', 'POST'])
@guest_required
@limiter.limit("5 per minute")
def admin_login():
    """
    Administrator login portal.
    Admin accounts cannot be self-registered and must be seeded.
    """
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        next_page = request.args.get('next') or request.form.get('next')

        is_valid, error_msg = validate_login(email, password)
        if not is_valid:
            flash(error_msg, 'error')
            return render_template('auth/admin_login.html', email=email), 400

        admin = Admin.get_by_email(email)
        if not admin or not admin.check_password(password):
            flash("Invalid administrator credentials.", 'error')
            return render_template('auth/admin_login.html', email=email), 401

        # Establish admin session
        session.clear()
        session['admin_id'] = admin.id
        session['admin_name'] = admin.name
        session['admin_email'] = admin.email
        session['role'] = 'admin'

        flash(f"Admin authentication verified. Welcome, {admin.name}!", 'success')

        if _is_safe_redirect_target(next_page):
            return redirect(next_page)
        return redirect(url_for('admin.dashboard'))

    return render_template('auth/admin_login.html')


@auth_bp.route('/admin/logout', methods=['GET', 'POST'])
def admin_logout():
    """
    Administrator logout endpoint. Clears session and redirects to admin login.
    """
    session.clear()
    flash("Administrator session ended.", 'info')
    return redirect(url_for('auth.admin_login'))