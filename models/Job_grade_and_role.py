from odoo import models, fields


class JobGrade(models.Model):
    _name = 'job.grade'
    _description = 'Job Grade'

    name = fields.Char(string="Grade Name", required=True)
    code = fields.Char(string="Grade Code")  # e.g., junior/mid/senior/executive


class JobRole(models.Model):
    _name = 'job.role'
    _description = 'Job Role'

    name = fields.Char(string="Role Name", required=True)
    code = fields.Char(string="Role Code")  # e.g., acc/it/secretary
