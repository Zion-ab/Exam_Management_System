from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class ExamQuestionLine(models.Model):
    _name = 'exam.question.line'
    _description = 'Exam Question Line'

    display_id = fields.Many2one('exam.question.display', string='Question Display', ondelete='cascade')
    name = fields.Text(string='Question Text', required=True)

    question_type = fields.Selection([
        ('multiple_choice', 'Multiple Choice'),
        ('true_false', 'True/False'),
        ('essay', 'Essay'),
    ], string='Question Type', required=True)

    # Multiple Choice fields
    option_a = fields.Char(string='Option A', help="First option for multiple-choice questions.")
    option_b = fields.Char(string='Option B', help="Second option for multiple-choice questions.")
    option_c = fields.Char(string='Option C', help="Third option for multiple-choice questions.")
    option_d = fields.Char(string='Option D', help="Fourth option for multiple-choice questions.")
    correct_answer = fields.Char(string='Correct Answer', help="Specify the correct option (A, B, C, or D).")

    # True/False
    true_false_answer = fields.Selection([
        ('true', 'True'),
        ('false', 'False'),
    ], string='True/False Answer', help="Select either True or False.")

    # Essay
    essay_answer = fields.Text(string='Essay Answer', help="Provide the essay response here.")


    @api.constrains('question_type', 'option_a', 'option_b', 'option_c', 'option_d', 'true_false_answer',
                    'essay_answer')
    def _check_question_fields(self):
        for record in self:
            if record.question_type == 'multiple_choice':
                if not any([record.option_a, record.option_b, record.option_c, record.option_d]):
                    raise ValidationError(_("At least one option must be provided for multiple-choice questions."))
            elif record.question_type == 'true_false':
                if not record.true_false_answer:
                    raise ValidationError(_("A true/false answer must be provided for true/false questions."))
            elif record.question_type == 'essay':
                if not record.essay_answer:
                    raise ValidationError(_("An essay answer must be provided for essay questions."))
