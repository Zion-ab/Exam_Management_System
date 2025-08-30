from odoo import models, fields, api


class Employee(models.Model):
    _inherit = 'hr.employee'

    image_1920 = fields.Binary("Image", attachment=True)
    branch_id = fields.Many2one('res.branch', string="Branch")
    employee_code = fields.Char(string="Employee ID")
    dob = fields.Date(string="Date of Birth")
    gender = fields.Selection([('male', 'Male'), ('female', 'Female')])
    grade = fields.Many2one('job.grade', string="Job Grade")
    position = fields.Many2one('job.role', string="Job Role")

    login = fields.Char(string="Login", required=True)
    password = fields.Char(string="Password")
    email = fields.Char(string="Email")
    lang = fields.Selection(
        selection=lambda self: self.env['res.lang'].get_installed(),
        string="Language",
        default=lambda self: self.env.user.lang,
    )
    tz = fields.Selection(
        selection='_tz_get',
        string='Timezone',
        default=lambda self: self.env.user.tz,
        help="The user's timezone.",
    )

    role = fields.Selection([
        ('hr', 'HR Admin'),
        ('examiner', 'Examiner'),
        ('candidate', 'Candidate')
    ], string="Role", required=True, default='candidate')

    exam_result_ids = fields.One2many('exam.result', 'employee_id', string="Exam Results")

    user_id = fields.Many2one('res.users', string="Related User", ondelete='set null')

    groups_id = fields.Many2many(
        'res.groups',
        'hr_employee_groups_rel',
        'employee_id',
        'group_id',
        string="Access Groups"
    )

    @api.model
    def _tz_get(self):
        return [(tz, tz) for tz in fields.Selection._tz_get()]

    @api.model
    def create(self, vals):
        employee = super().create(vals)

        if vals.get('login') and vals.get('password'):
            base_group = self.env.ref('base.group_user')
            role_group_map = {
                'hr': [self.env.ref('Exam_Management.group_exam_hr_admin').id],
                'examiner': [self.env.ref('Exam_Management.group_exam_examiner').id],
                'candidate': [self.env.ref('Exam_Management.group_exam_candidate').id],
            }
            role_groups = role_group_map.get(vals.get('role'), [])

            # Also add Employees / Officer group for HR admins
            if vals.get('role') == 'hr':
                hr_employee_group = self.env.ref('hr.group_hr_user')  # the group that can access employee_ids
                role_groups.append(hr_employee_group.id)

            all_group_ids = list(set([base_group.id] + role_groups))

            # Include any additional groups from form
            if vals.get('groups_id'):
                for command in vals['groups_id']:
                    if isinstance(command, (list, tuple)) and len(command) > 2:
                        all_group_ids.extend(command[2])
                    elif isinstance(command, int):
                        all_group_ids.append(command)
                all_group_ids = list(set(all_group_ids))

            # Create linked user
            user = self.env['res.users'].with_context(no_reset_password=True).create({
                'name': employee.name,
                'login': vals['login'],
                'email': vals.get('email'),
                'groups_id': [(6, 0, all_group_ids)],
                'password': vals['password'],
            })
            employee.user_id = user.id

        return employee

    def write(self, vals):
        for employee in self:
            if employee.user_id:
                user_vals = {}
                if 'login' in vals:
                    user_vals['login'] = vals['login']
                if 'password' in vals:
                    user_vals['password'] = vals['password']
                    # Update groups if role or groups_id changed
                    if 'groups_id' in vals or 'role' in vals:
                        groups = []
                        if 'groups_id' in vals:
                            for command in vals['groups_id']:
                                if isinstance(command, (list, tuple)) and len(command) > 2:
                                    groups.extend(command[2])
                                elif isinstance(command, int):
                                    groups.append(command)

                        base_group = self.env.ref('base.group_user')
                        role = vals.get('role', employee.role)
                        role_groups = []
                        if role == 'hr':
                            role_groups = [self.env.ref('Exam_Management.group_exam_hr_admin').id,
                                           self.env.ref('hr.group_hr_user').id]  # Give access to employee_ids
                        elif role == 'examiner':
                            role_groups = [self.env.ref('Exam_Management.group_exam_examiner').id]
                        elif role == 'candidate':
                            role_groups = [self.env.ref('Exam_Management.group_exam_candidate').id]

                        all_group_ids = list(set([base_group.id] + groups + role_groups))
                        user_vals['groups_id'] = [(6, 0, all_group_ids)]

                    if user_vals:
                        employee.user_id.write(user_vals)

                vals.pop('password', None)
                return super().write(vals)
