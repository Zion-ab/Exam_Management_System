from collections import defaultdict
from odoo import models, fields, api

class ExamResult(models.Model):
    _name = 'exam.result'
    _description = 'Exam Result'

    taker_id = fields.Many2one('exam.takers', string='Exam Taker')  # Optional
    employee_id = fields.Many2one('hr.employee', string='Employee', required=True)
    exam_id = fields.Many2one('exam.management', string='Exam', required=True)
    score = fields.Float(string='Score', compute='_compute_score', store=True)
    passed = fields.Boolean(string='Passed', compute='_compute_passed', store=True)
    remarks = fields.Text(string='Remarks')
    ranking = fields.Integer(string='Ranking', compute='_compute_ranking', store=True)
    department_id = fields.Many2one(related='employee_id.department_id', string='Department', readonly=True)
    submitted_by_id = fields.Many2one('res.users', string='Submitted By', readonly=True)
    submission_datetime = fields.Datetime(string='Submitted At', readonly=True)
    submission_id = fields.Many2one('exam.submission', string='Submission')

    @api.depends('submission_id.total_score', 'submission_id.status')
    def _compute_score(self):
        for rec in self:
            if rec.submission_id and rec.submission_id.status == 'graded':
                rec.score = rec.submission_id.total_score or 0.0

                # Use sudo() to safely read employee and answers
                answers = rec.submission_id.answer_ids.sudo()
                rec.remarks = "\n".join([
                    f"{ans.question_id.name}: {ans.examiner_comment or ''}"
                    for ans in answers
                    if ans.examiner_comment
                ])
            else:
                rec.score = 0.0
                rec.remarks = ''

    @api.depends('submission_id.total_score', 'submission_id.total_possible', 'exam_id.passing_score')
    def _compute_passed(self):
        for rec in self:
            if rec.submission_id and rec.submission_id.total_possible:
                score_percentage = (rec.submission_id.total_score / rec.submission_id.total_possible) * 100
                passing_percentage = rec.exam_id.passing_score or 50.0
                rec.passed = score_percentage >= passing_percentage
            else:
                rec.passed = False

    @api.depends('exam_id')
    def _compute_ranking(self):
        for rec in self:
            if rec.exam_id:
                # Get all candidates for the same exam
                candidates = self.search([('exam_id', '=', rec.exam_id.id)])
                # Sort by score (descending)
                ranked_candidates = candidates.sorted(key=lambda r: r.score, reverse=True)

                # Assign unique ranking based on sorted order
                current_rank = 0
                previous_score = None

                for idx, candidate in enumerate(ranked_candidates):
                    # Only increment rank if the score changes
                    if candidate.score != previous_score:
                        current_rank = idx + 1
                        previous_score = candidate.score
                    candidate.ranking = current_rank

    def action_report_generic_pdf(self):
        return self.env.ref('Exam_Management.action_report_generic_pdf').report_action(self)

    @api.model
    def create_missing_results(cls, exam_id):
        exam = cls.env['exam.management'].browse(exam_id)
        submissions = cls.env['exam.submission'].search([
            ('exam_id', '=', exam.id),
            ('status', '=', 'graded')
        ])

        for submission in submissions:
            exists = cls.search([
                ('exam_id', '=', exam.id),
                ('employee_id', '=', submission.employee_id.id)
            ], limit=1)

            if not exists:
                cls.create({
                    'employee_id': submission.employee_id.id,
                    'exam_id': exam.id,
                    'submission_id': submission.id,  # link to submission
                    'score': submission.total_score,
                    'remarks': "\n".join([
                        f"{ans.question_id.name}: {ans.examiner_comment or ''}"
                        for ans in submission.answer_ids
                        if ans.examiner_comment
                    ])
                })

    @api.model
    def create(self, vals):
        # Set submission info automatically on creation
        if not vals.get('submitted_by_id'):
            vals['submitted_by_id'] = self.env.uid
        if not vals.get('submission_datetime'):
            vals['submission_datetime'] = fields.Datetime.now()
        return super(ExamResult, self).create(vals)
