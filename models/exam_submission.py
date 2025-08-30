from odoo import models, fields, api
from odoo.exceptions import UserError

class ExamSubmission(models.Model):
    _name = 'exam.submission'
    _description = 'Exam Submission (Attempt)'

    exam_id = fields.Many2one('exam.management', string="Exam", required=True)
    employee_id = fields.Many2one('hr.employee', string="Candidate", required=True)
    submission_date = fields.Datetime(string="Submission Date", default=fields.Datetime.now)
    total_score = fields.Float(string="Total Score", compute='_compute_scores', store=True)
    total_possible = fields.Float(string="Total Possible", compute='_compute_total_possible', store=True)
    status = fields.Selection([
        ('pending', 'Pending'),
        ('graded', 'Graded'),
        ('disqualified', 'Disqualified'),
    ], compute='_compute_status', store=True, string="Status", default='pending')
    examiner_comment = fields.Text(string="Examiner Comment")
    answer_ids = fields.One2many('exam.answer', 'submission_id', string='Answers')
    examiner_id = fields.Many2one('res.users', string="Examiner")

    essay_answer_ids = fields.One2many(
        'exam.answer',
        'submission_id',
        string="Essay Answers",
        domain=[('is_essay', '=', True)]
    )

    objective_answer_ids = fields.One2many(
        'exam.answer',
        'submission_id',
        string="Objective Answers",
        domain=[('is_essay', '=', False)]
    )

    @api.depends('answer_ids.score')
    def _compute_scores(self):
        for rec in self:
            rec.total_score = sum(answer.score or 0.0 for answer in rec.answer_ids)
            if rec.total_score > rec.total_possible:
                raise UserError(
                    f"Total score ({rec.total_score}) cannot exceed total possible ({rec.total_possible})!"
                )

    @api.depends('answer_ids.question_id.mark')
    def _compute_total_possible(self):
        for rec in self:
            rec.total_possible = sum(answer.question_id.mark or 0.0 for answer in rec.answer_ids)

    @api.depends('answer_ids.status', 'status')
    def _compute_status(self):
        for rec in self:
            if rec.status == 'disqualified':
                continue
            if rec.answer_ids and all(ans.status == 'graded' for ans in rec.answer_ids):
                rec.status = 'graded'
            else:
                rec.status = 'pending'

    def write(self, vals):
        # Prevent manual score changes for non-essay questions
        for submission in self:
            if 'answer_ids' in vals or 'score' in vals:
                for answer in submission.answer_ids:
                    if answer.question_id.question_type != 'essay':
                        if 'score' in vals:
                            raise UserError(
                                f"Score for non-essay question '{answer.question_id.name}' cannot be manually changed!"
                            )

        res = super().write(vals)

        for submission in self:
            updated = False
            # Auto-grade non-essay questions
            for answer in submission.answer_ids:
                if answer.question_id.question_type != 'essay' and answer.status != 'graded':
                    question_type = answer.question_id.question_type
                    correct = False

                    if question_type == 'multiple_choice':
                        user_ans = (answer.answer_text or "").strip().lower()
                        correct_ans = (answer.question_id.correct_answer or "").strip().lower()
                        correct = user_ans == correct_ans

                    elif question_type == 'true_false':
                        user_ans = (answer.answer_text or "").strip().lower()
                        correct_ans = (str(answer.question_id.correct_answer) or "").strip().lower()
                        correct = user_ans == correct_ans

                    answer.is_correct = correct
                    answer.score = answer.question_id.mark if correct else 0.0
                    answer.status = 'graded'
                    updated = True

            if updated:
                # Recompute totals
                submission._compute_total_possible()
                submission._compute_scores()
                submission._compute_status()

            # Update or create linked Exam Result
            # Update or create linked Exam Result
            if submission.status == 'graded':
                result = self.env['exam.result'].sudo().search([('submission_id', '=', submission.id)], limit=1)
                if not result:
                    self.env['exam.result'].sudo().create({
                        'employee_id': submission.employee_id.id,
                        'exam_id': submission.exam_id.id,
                        'submission_id': submission.id,
                    })
                else:
                    result.sudo()._compute_score()


        # Log graded submissions
        for submission in self.filtered(lambda s: s.status == 'graded'):
            self.env['exam.activity.log'].create({
                'user_id': self.env.uid,
                'action': 'Submission Graded',
                'description': (
                    f'Submission for exam "{submission.exam_id.name}" by employee '
                    f'"{submission.employee_id.name}" graded with total score {submission.total_score} by {self.env.user.name}.'
                ),
            })
        return res


