from odoo import models, fields

class ResBranch(models.Model):
    _name = 'res.branch'
    _description = 'Bank Branch'

    name = fields.Char(string="Branch Name", required=True)
    code = fields.Char(string="Branch Code")

