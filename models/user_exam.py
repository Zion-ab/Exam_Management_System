from odoo import models, fields, api
import time


class ExamQuestionDisplay(models.Model):
    _name = 'exam.question.display'
    _description = 'Display Exam Questions'

    exam_id = fields.Many2one('exam.management', string='Exam', required=True)

    mcq_lines = fields.One2many(
        'exam.question', compute='_compute_mcq_lines', string='Multiple Choice Questions', store=False)
    tf_lines = fields.One2many(
        'exam.question', compute='_compute_tf_lines', string='True/False Questions', store=False)
    essay_lines = fields.One2many(
        'exam.question', compute='_compute_essay_lines', string='Essay Questions', store=False)

    @api.depends('exam_id')
    def _compute_mcq_lines(self):
        for rec in self:
            rec.mcq_lines = rec.exam_id and rec.exam_id.question_ids.filtered(lambda q: q.question_type == 'multiple_choice') or False

    @api.depends('exam_id')
    def _compute_tf_lines(self):
        for rec in self:
            rec.tf_lines = rec.exam_id and rec.exam_id.question_ids.filtered(lambda q: q.question_type == 'true_false') or False

    @api.depends('exam_id')
    def _compute_essay_lines(self):
        for rec in self:
            rec.essay_lines = rec.exam_id and rec.exam_id.question_ids.filtered(lambda q: q.question_type == 'essay') or False


    @api.model
    def submit_exam(self):

        pass
