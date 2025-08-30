from odoo import models, fields, api
from odoo.exceptions import ValidationError

class ExamManagementFile(models.Model):
    _name = 'exam.management.file'
    _description = 'Exam CSV File'

    exam_id = fields.Many2one('exam.management', string='Exam', ondelete='cascade')
    question_import_id = fields.Many2one('question.import', string='Question Import', ondelete='cascade')
    file_data = fields.Binary(string='CSV File', required=True)
    file_name = fields.Char(string='Filename')

    @api.constrains('exam_id', 'question_import_id')
    def _check_exclusive_relation(self):
        for record in self:
            if not record.exam_id and not record.question_import_id:
                raise ValidationError("Either Exam or Question Import must be specified.")
            if record.exam_id and record.question_import_id:
                raise ValidationError("Cannot be linked to both Exam and Question Import.")