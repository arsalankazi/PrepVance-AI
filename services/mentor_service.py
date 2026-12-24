"""
services/mentor_service.py

Mentor-scoped read-only queries — assigned batches, students, access checks.
"""

from models.mentor_batch_assignment import MentorBatchAssignment
from models.batch import Batch
from models.user import User
from models.interview_session import InterviewSession
from models.interview_report import InterviewReport
from models.question_feedback import QuestionFeedback


def get_assigned_batches(mentor_user_id):
    """Return list of Batch objects assigned to this mentor."""
    batch_ids = MentorBatchAssignment.get_batch_ids_for_mentor(mentor_user_id)
    batches = []
    for bid in batch_ids:
        b = Batch.get_by_id(bid)
        if b:
            batches.append(b)
    return batches


def mentor_can_access_batch(mentor_user_id, batch_id):
    return MentorBatchAssignment.mentor_has_batch(mentor_user_id, batch_id)


def mentor_can_access_student(mentor_user_id, student_user_id):
    """True only if student is role='student' and batch_id is in mentor's assigned batches."""
    if not mentor_user_id or not student_user_id:
        return False
    student = User.get_by_id(student_user_id)
    if not student or student.role != 'student' or not student.batch_id:
        return False
    return MentorBatchAssignment.mentor_has_batch(mentor_user_id, student.batch_id)


def get_students_in_batches(batch_ids):
    """Return list of User objects (students) whose batch_id is in batch_ids."""
    if not batch_ids:
        return []
    return User.get_students_for_batches(batch_ids)


def get_student_summary(student_user_id):
    """Read-only summary for a single student."""
    if not student_user_id:
        return None
    student = User.get_by_id(student_user_id)
    if not student or student.role != 'student':
        return None

    full_sessions = InterviewSession.get_full_interviews_by_user(student.id)
    reports = InterviewReport.get_all_by_user(student.id)
    evaluated = [r for r in reports if r.get('analysis_available') and r.get('overall_score') is not None]
    avg_score = round(sum(r['overall_score'] for r in evaluated) / len(evaluated)) if evaluated else None

    weak_topics = QuestionFeedback.get_weak_topics_by_user(student.id, session_type='full_interview')

    return {
        'student': student,
        'total_sessions': len(full_sessions),
        'completed_sessions': sum(1 for s in full_sessions if s.status == 'completed'),
        'avg_score': avg_score,
        'weak_topics_count': len(weak_topics),
        'weak_topics': weak_topics,
        'reports': reports,
    }