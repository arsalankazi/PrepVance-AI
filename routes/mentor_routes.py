"""
routes/mentor_routes.py

Read-only Mentor Dashboard routes.
- All GET only. No POST/PUT/DELETE.
- @mentor_required + per-batch / per-student ownership checks.
"""

from flask import Blueprint, render_template, session, abort, flash, redirect, url_for
from utils.decorators import mentor_required
from services import mentor_service
from services import analytics_service
from models.batch import Batch


mentor_bp = Blueprint('mentor', __name__, url_prefix='/mentor')


@mentor_bp.route('/dashboard', methods=['GET'])
@mentor_required
def dashboard():
    """Mentor dashboard — assigned batches + summary."""
    mentor_user_id = session.get('mentor_user_id') or session.get('user_id')
    batches = mentor_service.get_assigned_batches(mentor_user_id)

    batch_cards = []
    for b in batches:
        summary = analytics_service.batch_summary(b.id) or {}
        batch_cards.append({
            'batch': b,
            'student_count': summary.get('student_count', 0),
            'total_sessions': summary.get('total_sessions', 0),
            'avg_score': summary.get('avg_score'),
            'top_weak_topics': summary.get('top_weak_topics', []),
        })

    return render_template('mentor/dashboard.html', batch_cards=batch_cards)


@mentor_bp.route('/batch/<int:batch_id>', methods=['GET'])
@mentor_required
def batch_detail(batch_id):
    """Read-only view of one assigned batch and its students."""
    mentor_user_id = session.get('mentor_user_id') or session.get('user_id')

    if not mentor_service.mentor_can_access_batch(mentor_user_id, batch_id):
        abort(403)

    batch = Batch.get_by_id(batch_id)
    if not batch:
        flash("Batch not found.", "error")
        return redirect(url_for('mentor.dashboard'))

    students = mentor_service.get_students_in_batches([batch_id])
    student_rows = []
    for s in students:
        summary = mentor_service.get_student_summary(s.id) or {}
        student_rows.append({
            'student': s,
            'total_sessions': summary.get('total_sessions', 0),
            'completed_sessions': summary.get('completed_sessions', 0),
            'avg_score': summary.get('avg_score'),
            'weak_topics_count': summary.get('weak_topics_count', 0),
        })

    return render_template(
        'mentor/batch_detail.html',
        batch=batch,
        student_rows=student_rows
    )


@mentor_bp.route('/student/<int:user_id>', methods=['GET'])
@mentor_required
def student_detail(user_id):
    """Read-only view of a single student in an assigned batch."""
    mentor_user_id = session.get('mentor_user_id') or session.get('user_id')

    if not mentor_service.mentor_can_access_student(mentor_user_id, user_id):
        abort(403)

    summary = mentor_service.get_student_summary(user_id)
    if not summary:
        flash("Student not found.", "error")
        return redirect(url_for('mentor.dashboard'))

    return render_template(
        'mentor/student_detail.html',
        student=summary['student'],
        total_sessions=summary['total_sessions'],
        completed_sessions=summary['completed_sessions'],
        avg_score=summary['avg_score'],
        weak_topics=summary['weak_topics'],
        reports=summary['reports'],
    )