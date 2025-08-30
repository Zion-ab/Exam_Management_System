from odoo import models, fields, api

class ExamAnswer(models.Model):
    _name = 'exam.answer'
    _description = 'Candidate Answer'

    submission_id = fields.Many2one('exam.submission', string="Submission", required=True)
    exam_id = fields.Many2one('exam.management', string="Exam", required=True)
    question_id = fields.Many2one('exam.question', string="Question", required=True)
    employee_id = fields.Many2one('hr.employee', string="Candidate", required=True)

    answer_text = fields.Text(string="Answer")
    is_correct = fields.Boolean(string="Correct", default=False)
    score = fields.Float(string="Score", default=0.0)
    mark = fields.Float(string="Mark", related='question_id.mark', store=True)

    # Question type copied here
    question_type = fields.Selection(
        selection=[
            ('essay', 'Essay'),
            ('multiple_choice', 'Multiple Choice'),
            ('true_false', 'True/False')
        ],
        string="Question Type",
        compute='_compute_question_type',
        store=True
    )

    # Control whether it's essay for view logic
    is_essay = fields.Boolean(string="Is Essay", compute='_compute_is_essay', store=True)

    status = fields.Selection([
        ('pending', 'Pending'),
        ('graded', 'Graded')
    ], string="Status", default='graded')

    examiner_comment = fields.Text(string="Examiner Comment")

    @api.depends('question_id')
    def _compute_question_type(self):
        for rec in self:
            rec.question_type = rec.question_id.question_type

    @api.depends('question_type')
    def _compute_is_essay(self):
        for rec in self:
            rec.is_essay = rec.question_type == 'essay'

    @api.onchange('is_essay')
    def _onchange_is_essay(self):
        for rec in self:
            if not rec.is_essay:
                rec.score = rec.question_id.mark or 0.0  # Or 0.0 if incorrect
            else:
                # Keep score editable — grader will fill it
                pass

    @api.model
    def create(self, vals):
        question = self.env['exam.question'].browse(vals.get('question_id'))

        if question.question_type == 'essay':
            vals['status'] = 'pending'
            vals['is_correct'] = False
            vals['score'] = 0.0  # Essay graded later
        else:
            vals['status'] = 'graded'
            correct_answer = question.correct_answer.strip().lower() if question.correct_answer else ''
            given_answer = (vals.get('answer_text') or '').strip().lower()
            if correct_answer and given_answer == correct_answer:
                vals['is_correct'] = True
                vals['score'] = question.mark
            else:
                vals['is_correct'] = False
                vals['score'] = 0.0

        return super().create(vals)
