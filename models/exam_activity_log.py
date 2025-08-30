from odoo import models, fields

class ExamActivityLog(models.Model):
    _name = 'exam.activity.log'
    _description = 'Exam Activity Log'
    _order = 'timestamp desc'

    timestamp = fields.Datetime(
        string="Timestamp",
        default=fields.Datetime.now,
        required=True
    )
    user_id = fields.Many2one(
        'res.users',
        string="User",
        required=True
    )
    action = fields.Char(
        string="Action",
        required=True
    )
    description = fields.Text(string="Description")
    exam_id = fields.Many2one(
        'exam.management',
        string="Related Exam"
    )
