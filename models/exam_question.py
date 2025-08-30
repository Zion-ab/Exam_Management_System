from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ExamQuestion(models.Model):
    _name = 'exam.question'
    _description = 'Exam Questions'

    exam_type = fields.Selection([
        ('recruitment', 'Recruitment'),
        ('promotion', 'Promotion'),
    ], string="Exam Type", required=True, tracking=True)
    grade = fields.Many2one('job.grade', string="Job Grade")
    position = fields.Many2one('job.role', string="Job Role")
    name = fields.Text(string='Question Text', required=True)
    question_type = fields.Selection([
        ('true_false', 'True/False'),
        ('multiple_choice', 'Multiple Choice'),
        ('essay', 'Essay'),
    ], string='Question Type', required=True)

    # Only for MCQ
    correct_answer = fields.Selection([
        ('A','A'),('B','B'),('C','C'),('D','D')
    ], string='Correct Answer')

    # Only for True/False
    true_false_answer = fields.Selection([
        ('True','True'),
        ('False','False')
    ], string='True/False Answer')

    essay_answer = fields.Text(string='Expected Essay Answer')

    option_a = fields.Char(string='Option A')
    option_b = fields.Char(string='Option B')
    option_c = fields.Char(string='Option C')
    option_d = fields.Char(string='Option D')

    mark = fields.Float(string='Mark', default=1.0, required=True)

    exam_ids = fields.Many2many(
        'exam.management',
        'exam_question_rel',
        'question_id',
        'exam_id',
        string='Used In Exams')

    @api.constrains('question_type', 'option_a', 'option_b', 'option_c', 'option_d', 'true_false_answer','correct_answer')
    def _check_required_fields_based_on_type(self):
        for record in self:
            if record.question_type == 'multiple_choice':
                missing_options = [opt for opt in ['option_a','option_b','option_c','option_d'] if not getattr(record,opt)]
                if missing_options or not record.correct_answer:
                    raise ValidationError("All options (A-D) and Correct Answer must be provided for multiple choice questions.")
            elif record.question_type == 'true_false':
                if not record.true_false_answer:
                    raise ValidationError("True/False answer must be specified.")

    def remove_duplicate_questions(self):
        Question = self.env['exam.question']
        all_questions = Question.search([])
        seen = set()
        to_delete = Question.browse()  # empty recordset

        for question in all_questions:
            identifier = (
                (question.name or '').strip().lower(),
                question.question_type,
                (question.correct_answer or '').strip().lower(),
                (question.option_a or '').strip().lower(),
                (question.option_b or '').strip().lower(),
                (question.option_c or '').strip().lower(),
                (question.option_d or '').strip().lower(),
                question.true_false_answer or '',
                (question.essay_answer or '').strip().lower(),
                question.exam_type,
                question.job_grade or '',
                question.job_role or '',
            )
            if identifier in seen:
                to_delete |= question  # union, safer than +=
            else:
                seen.add(identifier)

        count = len(to_delete)
        if count:
            to_delete.unlink()

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': 'Duplicate Removal',
                'message': f'{count} duplicate questions were removed. One of each was kept.',
                'type': 'success',
                'sticky': False,
            }
        }