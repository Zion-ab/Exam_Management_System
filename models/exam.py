from odoo import models, fields, api
from odoo.exceptions import ValidationError
import random
import base64
import csv
import io
import logging


class GlobalAnalytics(models.Model):
    _name = "global.analytics"
    _description = "Global Analytics Dashboard"
    _rec_name = 'id'

    total_exams_count = fields.Integer(string="Total Exams Count", default=0)
    total_candidates_count = fields.Integer(string="Total Candidates Count", default=0)
    pending_grading_count = fields.Integer(string="Pending Grading Count", default=0)
    recruitment_exams_count = fields.Integer(string="Recruitment Exams Count", default=0)
    promotion_exams_count = fields.Integer(string="Promotion Exams Count", default=0)

    def refresh_analytics(self):
        for record in self:
            total_exams = self.env['exam.management'].search_count([])
            total_candidates = self.env['hr.employee'].search_count([('user_id', '!=', False)])
            submissions = self.env['exam.submission'].search([])
            pending_grading = len(submissions.filtered(lambda s: s.status == 'pending'))
            all_exams = self.env['exam.management'].search([])
            recruitment_exams = len(all_exams.filtered(lambda e: e.exam_type == 'recruitment'))
            promotion_exams = len(all_exams.filtered(lambda e: e.exam_type == 'promotion'))

            record.write({
                'total_exams_count': total_exams,
                'total_candidates_count': total_candidates,
                'pending_grading_count': pending_grading,
                'recruitment_exams_count': recruitment_exams,
                'promotion_exams_count': promotion_exams,
            })

    @api.model
    def create_default_dashboard(self):
        if not self.search([]):
            self.create({})  # All default values are 0


class ExamManagement(models.Model):
    _name = "exam.management"
    _description = "Exam Master"
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string="Exam Title", required=True)
    department_id = fields.Many2one('hr.department', string="Department")
    number_of_questions = fields.Integer(string="Number of Questions")
    total_questions = fields.Integer(string='Total Questions', compute='_compute_total_questions', store=True)
    passing_score = fields.Float(string="Passing Score (%)", required=True)
    scheduled_datetime = fields.Datetime(string="Scheduled Date/Time")
    duration_minutes = fields.Integer(string="Duration (Minutes)")
    question_file = fields.Binary(string="Upload Questions (CSV)")
    question_file_name = fields.Char(string="File Name")
    exam_file_ids = fields.One2many('exam.management.file', 'exam_id', string="Upload Question Files")
    question_ids = fields.Many2many(
        'exam.question',
        'exam_question_rel',  # relation table name
        'exam_id',  # this model's column
        'question_id',  # target model's column
        string="Questions"
    )

    multiple_choice_count = fields.Integer(string="Number of Multiple Choice Questions", default=0)
    true_false_count = fields.Integer(string="Number of True/False Questions", default=0)
    essay_count = fields.Integer(string="Number of Essay Questions", default=0)
    result_ids = fields.One2many('exam.result', 'exam_id', string="Exam Results")

    auto_select = fields.Boolean(string="Automatically Select Questions", default=False)

    exam_type = fields.Selection([
        ('recruitment', 'Recruitment'),
        ('promotion', 'Promotion'),
    ], string="Exam Type", required=True)

    grade = fields.Many2one('job.grade', string="Job Grade")
    position = fields.Many2one('job.role', string="Job Role")

    question_type = fields.Selection([
        ('true_false', 'True/False'),
        ('multiple_choice', 'Multiple Choice'),
        ('essay', 'Essay'),
    ], string='Question Type')

    assigned_employees = fields.Many2many('hr.employee', string="Assigned Employees")
    responsible_hr = fields.Many2one('hr.employee', string="Responsible HR")
    remarks = fields.Text(string="Remarks")
    is_mandatory = fields.Boolean(string="Is Mandatory?", default=True)

    status = fields.Selection([
        ('active', 'Active'),
        ('inactive', 'Inactive'),
    ], string="Status", default='active')

    question_add_method = fields.Selection([
        ('automatic',
         'Automatically - System selects question randomly based on given categories and level'),
    ], string="Questions Add Method", required=True, default='automatic')

    examiner_ids = fields.Many2many('res.users', string="Examiner")
    start_time = fields.Datetime(string="Start Time", required=True)
    end_time = fields.Datetime(string="End Time", required=True)
    scramble_questions = fields.Boolean(string="Scramble Questions", default=True,
                                        help="If enabled, questions will be displayed in random order for each candidate")

    # Analytics computed fields
    assigned_employees_count = fields.Integer(string="Assigned Employees Count", compute='_compute_analytics_fields',
                                              store=True)
    passed_count = fields.Integer(string="Passed Count", compute='_compute_analytics_fields', store=True)
    failed_count = fields.Integer(string="Failed Count", compute='_compute_analytics_fields', store=True)
    pending_count = fields.Integer(string="Pending Count", compute='_compute_analytics_fields', store=True)
    disqualified_submissions_count = fields.Integer(string="Disqualified Submissions Count",
                                                    compute='_compute_analytics_fields', store=True)
    pass_rate = fields.Float(string="Pass Rate (%)", compute='_compute_analytics_fields', store=True)
    average_score = fields.Float(string="Average Score", compute='_compute_analytics_fields', store=True)
    score_distribution = fields.Text(string="Score Distribution", compute='_compute_analytics_fields', store=True)

    @api.model
    def create(self, vals):
        # Ensure Global Analytics record can be created without required exam fields
        if vals.get('name') == 'Global Analytics':
            vals = dict(vals)
            vals.setdefault('exam_type', 'recruitment')
            vals.setdefault('passing_score', 50.0)
            now = fields.Datetime.now()
            vals.setdefault('start_time', now)
            vals.setdefault('end_time', now)

        record = super(ExamManagement, self).create(vals)

        # Prepare exam questions if needed (skip for Global Analytics)
        if record.name != 'Global Analytics':
            if vals.get('question_add_method') == 'automatic' and not record.question_ids:
                record.prepare_exam_questions()

            # Log only for real exams
            self.env['exam.activity.log'].sudo().create({
                'user_id': self.env.user.id,
                'exam_id': record.id,
                'action': 'Exam Created',
                'description': f"Exam '{record.name}' was created by {self.env.user.name}"
            })

        return record

    def write(self, vals):
        res = super(ExamManagement, self).write(vals)
        for exam in self:
            changes = []
            if 'name' in vals:
                changes.append(f'Name changed to "{vals["name"]}"')
            if 'scheduled_datetime' in vals:
                changes.append(f'Scheduled datetime changed to {vals["scheduled_datetime"]}')
            if 'question_add_method' in vals or 'number_of_questions' in vals:
                exam.prepare_exam_questions()
            if changes:
                self.env['exam.activity.log'].sudo().create({
                    'user_id': self.env.user.id,
                    'exam_id': exam.id,
                    'action': 'Exam Updated',
                    'description': f'Exam "{exam.name}" updated: ' + ', '.join(changes),
                })
        return res

    @api.depends('question_ids')
    def _compute_total_questions(self):
        for record in self:
            record.total_questions = len(record.question_ids)

    def is_exam_open(self):
        now = fields.Datetime.now()
        return self.start_time <= now <= self.end_time

    @api.constrains('scheduled_datetime')
    def _check_schedule_date(self):
        for rec in self:
            if rec.scheduled_datetime and rec.scheduled_datetime < fields.Datetime.now():
                raise ValidationError("You cannot schedule an exam in the past.")

    def import_questions(self):
        for record in self:
            total_imported = 0
            questions_to_import = record.number_of_questions
            questions_to_link = []

            for exam_file in record.exam_file_ids:
                if total_imported >= questions_to_import:
                    break

                file_content = base64.b64decode(exam_file.file_data)
                file_io = io.StringIO(file_content.decode('utf-8'))
                reader = csv.reader(file_io)
                next(reader, None)  # Skip header

                for row in reader:
                    if total_imported >= questions_to_import:
                        break
                    if len(row) < 2:
                        continue

                    question_text = row[0].strip()
                    question_type = row[1].strip()

                    question_data = {
                        'name': question_text,
                        'question_type': question_type,
                        'exam_type': record.exam_type,
                        'grade': record.grade,
                        'position': record.position,
                    }

                    # Handle fields from CSV if available, otherwise use defaults from record
                    if len(row) > 7 and row[7].strip():  # Exam Type
                        csv_exam_type = row[7].strip().lower()
                        if csv_exam_type in ['recruitment', 'promotion']:
                            question_data['exam_type'] = csv_exam_type

                    # Job Grade (Many2one)
                    if len(row) > 8 and row[8].strip():
                        csv_grade = row[8].strip()
                        grade_rec = self.env['job.grade'].search([('name', '=ilike', csv_grade)], limit=1)
                        if grade_rec:
                            question_data['grade'] = grade_rec.id
                        else:
                            # Optional: create the record if it doesn't exist
                            grade_rec = self.env['job.grade'].create({'name': csv_grade})
                            question_data['grade'] = grade_rec.id

                    # Job Role (Many2one)
                    if len(row) > 9 and row[9].strip():
                        csv_position = row[9].strip()
                        position_rec = self.env['job.role'].search([('name', '=ilike', csv_position)], limit=1)
                        if position_rec:
                            question_data['position'] = position_rec.id
                        else:
                            # Optional: create the record if it doesn't exist
                            position_rec = self.env['job.role'].create({'name': csv_position})
                            question_data['position'] = position_rec.id
                    # Handle Mark field if available (column 11, 0-indexed)
                    if len(row) > 11 and row[11].strip():
                        try:
                            mark = float(row[11].strip())
                            question_data['mark'] = mark
                        except ValueError:
                            # If mark is not a valid number, use default
                            question_data['mark'] = 1.0
                    else:
                        question_data['mark'] = 1.0

                    if question_type == 'multiple_choice':
                        if len(row) > 6:
                            # Convert lowercase answer to uppercase to match model field
                            correct_answer = row[6].strip().upper()
                            question_data.update({
                                'option_a': row[2].strip(),
                                'option_b': row[3].strip(),
                                'option_c': row[4].strip(),
                                'option_d': row[5].strip(),
                                'correct_answer': correct_answer,
                            })
                        else:
                            raise ValidationError("Multiple choice questions require at least 7 columns.")

                    elif question_type == 'true_false':
                        if len(row) > 6:
                            question_data['true_false_answer'] = row[6].strip()
                        else:
                            raise ValidationError("True/False questions require a correct answer in column 7.")

                    elif question_type == 'essay':
                        if len(row) > 6:
                            question_data['essay_answer'] = row[6].strip()

                    else:
                        raise ValidationError(f"Unknown question type: {question_type}")

                    question = self.env['exam.question'].create(question_data)
                    questions_to_link.append(question.id)
                    total_imported += 1

            if questions_to_link:
                # Append to existing questions without duplication
                record.question_ids = [(4, qid) for qid in questions_to_link]

            if total_imported < questions_to_import:
                raise ValidationError(
                    f"Only {total_imported} valid questions imported from CSV files, but {questions_to_import} were expected."
                )

    def generate_scorecards(self):
        pass

    def prepare_exam_questions(self):
        if self.question_add_method == 'automatic':
            domain_base = [
                ('exam_type', '=', self.exam_type),
                ('position', '=', self.position.id if self.position else False),
                ('grade', '=', self.grade.id if self.grade else False)
            ]

            selected_questions = []

            def select_questions(q_type, count):
                domain = domain_base + [('question_type', '=', q_type)]
                questions = self.env['exam.question'].search(domain)
                if len(questions) < count:
                    raise ValidationError(f"Not enough {q_type.replace('_', ' ').title()} questions available.")
                return random.sample(questions.ids, count)

            if self.multiple_choice_count:
                selected_questions += select_questions('multiple_choice', self.multiple_choice_count)
            if self.true_false_count:
                selected_questions += select_questions('true_false', self.true_false_count)
            if self.essay_count:
                selected_questions += select_questions('essay', self.essay_count)

            self.question_ids = [(6, 0, selected_questions)]

    def action_review_selected_questions(self):
        self.ensure_one()

        # Build base domain safely for Many2one fields
        domain_base = [('exam_type', '=', self.exam_type)]
        if self.position:
            domain_base.append(('position', '=', self.position.id))
        if self.grade:
            domain_base.append(('grade', '=', self.grade.id))

        selected_questions = []

        def get_random_questions(q_type, count):
            domain = domain_base + [('question_type', '=', q_type)]
            questions = self.env['exam.question'].search(domain)
            if not questions:
                return []
            return random.sample(questions.ids, min(len(questions), count))

        if getattr(self, 'multiple_choice_count', 0):
            selected_questions += get_random_questions('multiple_choice', self.multiple_choice_count)
        if getattr(self, 'true_false_count', 0):
            selected_questions += get_random_questions('true_false', self.true_false_count)
        if getattr(self, 'essay_count', 0):
            selected_questions += get_random_questions('essay', self.essay_count)

        if not selected_questions:
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Warning',
                    'message': 'No questions found for the selected criteria.',
                    'type': 'warning',
                }
            }

        wizard = self.env['exam.question.review.wizard'].create({
            'exam_id': self.id,
            'question_ids': [(6, 0, selected_questions)],
        })

        return {
            'name': 'System Selected Questions (Review Only)',
            'type': 'ir.actions.act_window',
            'res_model': 'exam.question.review.wizard',
            'view_mode': 'form',
            'res_id': wizard.id,
            'target': 'new',
        }

    @api.depends('multiple_choice_count', 'true_false_count', 'essay_count')
    def _compute_number_of_questions(self):
        for record in self:
            record.number_of_questions = (
                    record.multiple_choice_count +
                    record.true_false_count +
                    record.essay_count
            )

    @api.depends('assigned_employees', 'result_ids.score', 'result_ids.passed', 'result_ids.submission_id.status')
    def _compute_analytics_fields(self):
        for exam in self:
            # Total assigned employees
            exam.assigned_employees_count = len(exam.assigned_employees)

            # Only consider graded submissions
            graded_results = exam.result_ids.filtered(lambda r: r.submission_id and r.submission_id.status == 'graded')

            # Passed count (graded and passed)
            exam.passed_count = len(graded_results.filtered(lambda r: r.passed))

            # Failed count (graded but did not pass)
            exam.failed_count = len(graded_results.filtered(lambda r: not r.passed))

            # Pending count (not yet graded)
            exam.pending_count = len(
                exam.result_ids.filtered(lambda r: r.submission_id and r.submission_id.status == 'pending'))

            # Disqualified submissions (if the field exists)
            if 'disqualified' in exam.result_ids._fields:
                exam.disqualified_submissions_count = len(exam.result_ids.filtered(lambda r: r.disqualified))
            else:
                exam.disqualified_submissions_count = 0

            # Average score (only graded)
            if graded_results:
                exam.average_score = sum(r.score for r in graded_results) / len(graded_results)
            else:
                exam.average_score = 0.0

            # Pass rate (%) based on assigned employees
            exam.pass_rate = (
                    exam.passed_count / exam.assigned_employees_count * 100) if exam.assigned_employees_count else 0.0

            # Score distribution (comma-separated graded scores)
            exam.score_distribution = ', '.join(str(r.score) for r in graded_results)

    def action_view_exam_results(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Exam Results',
            'res_model': 'exam.result',
            'view_mode': 'tree,form',
            'domain': [('exam_id', '=', self.id)],
            'context': {'default_exam_id': self.id},
        }
