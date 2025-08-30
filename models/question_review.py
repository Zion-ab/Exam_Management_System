from odoo import models, fields, api

class ExamQuestionReviewWizard(models.TransientModel):
    _name = "exam.question.review.wizard"
    _description = "Review Selected Questions"

    exam_id = fields.Many2one('exam.management', string="Exam")
    question_ids = fields.Many2many('exam.question', string='Questions')

    def action_confirm(self):
        for record in self:
            # Link the selected questions to the exam
            record.exam_id.question_ids = [(6, 0, record.question_ids.ids)]
        return {'type': 'ir.actions.act_window_close'}

    def action_cancel(self):
        return {'type': 'ir.actions.act_window_close'}