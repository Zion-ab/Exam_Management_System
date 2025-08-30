from odoo import models, fields, api

class ExamTaker(models.Model):
    _name = 'exam.taker'
    _description = 'Exam Taker'

    name = fields.Char(required=True)
    user_id = fields.Many2one('res.users', string='Portal User', required=True, ondelete='cascade')
    employee_id = fields.Many2one('hr.employee', string='Linked Employee')
    exam_ids = fields.Many2many('exam.management', string='Assigned Exams', compute='_compute_exam_ids', store=True)
    is_employee = fields.Boolean(string="Is Employee", compute="_compute_is_employee", store=True)

    @api.depends('employee_id')
    def _compute_is_employee(self):
        for record in self:
            record.is_employee = bool(record.employee_id)

    @api.depends('employee_id')
    def _compute_exam_ids(self):
        for record in self:
            if record.employee_id:
                exams = self.env['exam.management'].search([('assigned_employees', 'in', record.employee_id.id)])
                record.exam_ids = exams
            else:
                record.exam_ids = False

    @api.depends('user_id')
    def _compute_assigned_exams(self):
        for record in self:
            exams = self.env['exam.management']
            if record.employee_id:
                exams = record.employee_id.exam_result_ids.mapped('exam_id')
            record.exam_ids = exams



