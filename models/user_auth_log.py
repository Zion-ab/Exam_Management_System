from odoo import models, fields


class UserAuthLog(models.Model):
    _name = 'user.auth.log'
    _description = 'User Authentication Log'

    user_id = fields.Many2one('res.users', string='User', required=True)
    login_datetime = fields.Datetime(string='Login Time', default=fields.Datetime.now, required=True)
    ip_address = fields.Char(string='IP Address')
    action = fields.Selection([
        ('login', 'Login'),
        ('logout', 'Logout'),
    ], string='Action', required=True)