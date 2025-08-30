from odoo import http
from odoo.http import request
from werkzeug.exceptions import BadRequest
from odoo import fields
import json


class CandidatePortal(http.Controller):

    @http.route('/exam/login', type='http', auth='public', website=True)
    def exam_login(self, error=None, **kwargs):
        return request.render('Exam_Management.exam_login_template', {
            'error': error
        })

    # @http.route('/exam/logout', type='http', auth='user', website=True)
    # def exam_logout(self, **kwargs):
    #     """Logout and redirect to exam login page"""
    #     request.session.logout(keep_db=True)
    #     return request.redirect('/exam/login')

    @http.route('/exam/authenticate', type='http', auth='public', methods=['POST'], website=True, csrf=True)
    def exam_authenticate(self, **post):
        username = post.get('username')
        password = post.get('password')

        try:
            uid = request.session.authenticate(request.db, username, password)
            if uid:
                # Create log record for login
                request.env['user.auth.log'].sudo().create({
                    'user_id': uid,
                    'action': 'login',
                    'ip_address': request.httprequest.remote_addr,
                })
                return request.redirect('/exam/dashboard')
            else:
                return request.redirect('/exam/login?error=credentials')

        except BadRequest as e:
            if 'invalid CSRF token' in str(e):
                request.session.logout(keep_db=True)
                try:
                    uid = request.session.authenticate(request.db, username, password)
                    if uid:
                        # Log login here as well
                        request.env['user.auth.log'].sudo().create({
                            'user_id': uid,
                            'action': 'login',
                            'ip_address': request.httprequest.remote_addr,
                        })
                        return request.redirect('/exam/dashboard')
                    else:
                        return request.redirect('/exam/login?error=credentials')
                except Exception:
                    return request.redirect('/exam/login?error=credentials')
            else:
                raise
        except Exception:
            return request.redirect('/exam/login?error=credentials')

    @http.route('/exam/logout', type='http', auth='user', website=True)
    def exam_logout(self, **kwargs):
        # Log logout action before logging out user
        try:
            user = request.env.user
            if user and user.id:
                request.env['user.auth.log'].sudo().create({
                    'user_id': user.id,
                    'action': 'logout',
                    'ip_address': request.httprequest.remote_addr,
                })
        except Exception:
            pass  # avoid logout failure if logging fails

        request.session.logout(keep_db=True)
        return request.redirect('/exam/login')

    @http.route('/exam/dashboard', type='http', auth='user', website=True)
    def exam_dashboard(self, **kwargs):
        user = request.env.user

        # Only candidates should access the portal dashboard
        if user.has_group('Exam_Management.group_exam_hr_admin') or user.has_group(
                'Exam_Management.group_exam_examiner'):
            return request.redirect('/web')

        # Look for exam.taker (external user)
        exam_taker = request.env['exam.taker'].sudo().search([
            ('user_id', '=', user.id)
        ], limit=1)

        # Look for internal employee
        employee = request.env['hr.employee'].sudo().search([
            ('user_id', '=', user.id)
        ], limit=1)

        # Get assigned exams
        if exam_taker:
            assigned_exams = exam_taker.exam_ids.sudo()
        elif employee:
            assigned_exams = request.env['exam.management'].sudo().search([
                ('assigned_employees', 'in', employee.id)
            ])
        else:
            assigned_exams = []

        # Get all exam submissions for the employee
        all_submissions = []
        if employee:
            all_submissions = request.env['exam.submission'].sudo().search([
                ('employee_id', '=', employee.id)
            ], order='submission_date desc')

        # Calculate statistics for charts
        total_exams = len(all_submissions)
        graded_exams = len([s for s in all_submissions if s.status == 'graded'])
        pending_exams = total_exams - graded_exams

        # Calculate average score
        graded_submissions = [s for s in all_submissions if s.status == 'graded' and s.total_possible > 0]
        average_score = 0
        if graded_submissions:
            total_score = sum(s.total_score for s in graded_submissions)
            total_possible = sum(s.total_possible for s in graded_submissions)
            average_score = (total_score / total_possible) * 100 if total_possible > 0 else 0

        # Prepare data for charts
        exam_data = []
        for submission in all_submissions:
            exam_data.append({
                'exam_name': submission.exam_id.name,
                'submission_date': submission.submission_date.strftime(
                    '%Y-%m-%d %H:%M') if submission.submission_date else 'N/A',
                'status': submission.status,
                'score': submission.total_score,
                'total_possible': submission.total_possible,
                'percentage': (
                            submission.total_score / submission.total_possible * 100) if submission.total_possible > 0 else 0,
                'passed': submission.total_score >= (
                            submission.exam_id.passing_score / 100 * submission.total_possible) if submission.total_possible > 0 else False
            })

        return request.render('Exam_Management.exam_dashboard_template', {
            'user': user,
            'employee': employee,
            'exam_taker': exam_taker,
            'assigned_exams': assigned_exams,
            'all_submissions': all_submissions,
            'exam_data': exam_data,
            'total_exams': total_exams,
            'graded_exams': graded_exams,
            'pending_exams': pending_exams,
            'average_score': round(average_score, 1),
            'is_candidate': True,  # Only candidates access this portal
        })

    @http.route('/my/exams/<int:exam_id>/start', type='http', auth='user', website=True)
    def start_exam(self, exam_id, **kwargs):
        user = request.env.user
        now = fields.Datetime.now()

        employee = request.env['hr.employee'].sudo().search([('user_id', '=', user.id)], limit=1)
        exam = request.env['exam.management'].sudo().browse(exam_id)

        if not exam or not exam.exists():
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "The selected exam was not found."
            })

        # Check if employee is assigned
        if employee and employee not in exam.assigned_employees:
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "You are not assigned to this exam."
            })

        # External exam taker check
        exam_taker = request.env['exam.taker'].sudo().search([('user_id', '=', user.id)], limit=1)
        if exam_taker and exam not in exam_taker.exam_ids:
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "You are not allowed to take this exam."
            })

        # Check if time fields are set and valid
        if not exam.start_time or not exam.end_time:
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "Exam schedule is not set correctly."
            })

        if not (exam.start_time <= now <= exam.end_time):
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "The exam is not currently available."
            })

        # 🚨 Prevent retake - check for existing submissions
        domain = [('exam_id', '=', exam.id), ('status', '!=', 'disqualified')]
        if employee:
            domain.append(('employee_id', '=', employee.id))
        elif exam_taker:
            domain.append(('exam_taker_id', '=', exam_taker.id))

        existing_submission = request.env['exam.submission'].sudo().search(domain, limit=1)
        if existing_submission:
            return request.render("Exam_Management.exam_error_template", {
                'error_message': "You have already taken this exam."
            })

        # Get questions and apply scrambling if enabled
        questions = exam.question_ids.sudo()
        if exam.scramble_questions:
            question_ids = list(questions.ids)
            import random
            random.shuffle(question_ids)
            questions = request.env['exam.question'].sudo().browse(question_ids)

        return request.render('Exam_Management.exam_paper_template', {
            'exam': exam,
            'questions': questions,
            'employee': employee,
            'user': user,
        })

    @http.route(['/my/exams/submit'], type='http', auth="user", website=True, csrf=True)
    def submit_exam(self, **post):
        user = request.env.user

        # Only candidates should submit exams
        if user.has_group('Exam_Management.group_exam_hr_admin') or user.has_group(
                'Exam_Management.group_exam_examiner'):
            return request.redirect('/web')

        exam_id = int(post.get('exam_id'))
        exam = request.env['exam.management'].sudo().browse(exam_id)
        employee = request.env.user.employee_id

        # Check if disqualified
        disqualified = post.get('disqualified') == 'true'
        violation_details = post.get('violation_details', '[]')

        try:
            violation_data = json.loads(violation_details)
        except:
            violation_data = []

        # Create violation notes
        violation_notes = ""
        if violation_data:
            violation_notes = "EXAMINATION VIOLATIONS DETECTED:\n"
            for violation in violation_data:
                violation_notes += f"- Warning {violation.get('warningNumber', 'N/A')}: {violation.get('message', 'Unknown violation')} at {violation.get('timestamp', 'Unknown time')}\n"
            violation_notes += f"\nRESULT: {'DISQUALIFIED' if disqualified else 'COMPLETED WITH VIOLATIONS'}"

        submission = request.env['exam.submission'].sudo().create({
            'exam_id': exam.id,
            'employee_id': employee.id,
            'status': 'disqualified' if disqualified else 'pending',
            # 'examiner_comment': violation_notes if violation_notes else False,
        })

        total_score = 0.0
        total_possible = 0.0

        for question in exam.question_ids:
            key = f'answer_{question.id}'
            answer = post.get(key)

            is_correct = False
            score = 0.0
            status = 'graded'

            if question.question_type in ['true_false', 'multiple_choice']:
                if isinstance(answer, str) and answer.strip().lower() == str(question.correct_answer).strip().lower():
                    is_correct = True
                    score = question.mark or 1.0
                else:
                    score = 0.0
            elif question.question_type == 'essay':
                status = 'pending'  # Essays need examiner grading
                score = 0.0
            else:
                continue

            total_score += score
            total_possible += question.mark or 1.0

            request.env['exam.answer'].sudo().create({
                'submission_id': submission.id,
                'exam_id': exam.id,
                'question_id': question.id,
                'employee_id': employee.id,
                'answer_text': answer or '',
                'is_correct': is_correct,
                'score': score,
                'status': status,
            })

        submission.sudo().write({
            'total_score': total_score,
            'total_possible': total_possible,
            # If essays exist, status pending, else graded
            'status': 'graded' if all(q.question_type != 'essay' for q in exam.question_ids) else 'pending',
        })

        request.env['exam.activity.log'].sudo().create({
            'user_id': request.env.user.id,
            'action': 'Submitted exam',
            'description': f'User {request.env.user.name} submitted exam {exam.name}',
        })
        return request.redirect('/exam/dashboard')
