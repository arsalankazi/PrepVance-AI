"""
services/analytics_service.py

Read-only batch-level analytics for the mentor dashboard.
"""

from models.user import User
from models.interview_session import InterviewSession
from models.interview_report import InterviewReport
from models.question_feedback import QuestionFeedback


def batch_summary(batch_id):
    """Aggregate stats for a batch: student count, total sessions, avg score, top weak topics."""
    if not batch_id:
        return None
    students = User.get_students_for_batches([batch_id])
    student_ids = [s.id for s in students]

    total_sessions = 0
    all_scores = []
    weak_topic_counts = {}

    for sid in student_ids:
        sessions = InterviewSession.get_full_interviews_by_user(sid)
        total_sessions += len(sessions)

        reports = InterviewReport.get_all_by_user(sid)
        for r in reports:
            if r.get('analysis_available') and r.get('overall_score') is not None:
                all_scores.append(r['overall_score'])

        wt = QuestionFeedback.get_weak_topics_by_user(sid, session_type='full_interview')
        for topic, data in wt.items():
            weak_topic_counts[topic] = weak_topic_counts.get(topic, 0) + data.get('count', 0)

    avg_score = round(sum(all_scores) / len(all_scores)) if all_scores else None
    top_weak = sorted(weak_topic_counts.items(), key=lambda kv: kv[1], reverse=True)[:5]

    return {
        'student_count': len(students),
        'total_sessions': total_sessions,
        'avg_score': avg_score,
        'top_weak_topics': [{'topic': t, 'count': c} for t, c in top_weak],
    }


def student_report_summary(student_user_id):
    """Read-only reports + weak topics summary for one student."""
    if not student_user_id:
        return None
    reports = InterviewReport.get_all_by_user(student_user_id)
    weak_topics = QuestionFeedback.get_weak_topics_by_user(student_user_id, session_type='full_interview')
    return {
        'reports': reports,
        'weak_topics': weak_topics,
    }