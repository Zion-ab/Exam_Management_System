from odoo import models, fields, api

class CandidateScorecard(models.Model):
    _name = "candidate.scorecard"
    _description = "Candidate Scorecard"

    candidate_id = fields.Many2one('hr.employee', string="Candidate", required=True)
    exam_id = fields.Many2one('exam.management', string="Exam", required=True)
    score = fields.Float(string="Score", required=True)
    feedback = fields.Text(string="Feedback")
    passed = fields.Boolean(string="Passed", compute="_compute_passed", store=True)
    ranking = fields.Integer(string="Ranking", compute="_compute_ranking", store=True)

    @api.depends('score', 'exam_id.passing_score')
    def _compute_passed(self):
        for record in self:
            record.passed = record.score >= (record.exam_id.passing_score or 50.0)

    @api.depends('exam_id')
    def _compute_ranking(self):
        for record in self:
            if record.exam_id:
                # Calculate ranking based on scores for the same exam
                candidates = self.search([('exam_id', '=', record.exam_id.id)])
                ranked_candidates = candidates.sorted(key=lambda r: r.score, reverse=True)
                record.ranking = ranked_candidates.ids.index(record.id) + 1 if record.id in ranked_candidates.ids else 0

    @api.model
    def create_scorecard(self, candidate_id, exam_id, score, feedback):
        """Create a scorecard for a candidate."""
        scorecard = self.create({
            'candidate_id': candidate_id,
            'exam_id': exam_id,
            'score': score,
            'feedback': feedback,
        })
        return scorecard


    @api.model
    def action_print_scorecard(self):
        return self.env.ref('exam.management.scorecard_report').report_action(self)