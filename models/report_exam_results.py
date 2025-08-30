from odoo import models
from collections import defaultdict


class ReportExamResults(models.AbstractModel):
    _name = 'report.exam_management.report_generic_pdf'
    _description = 'Exam Results PDF Report'

    def _get_report_values(self, docids, data=None):
        print("🟢 _get_report_values called with docids:", docids)

        records = self.env['exam.result'].browse(docids)

        total_candidates = len(records)
        total_passed = sum(1 for r in records if r.passed)
        total_failed = total_candidates - total_passed

        average_score = (
            sum(r.score for r in records if r.score is not None) / total_candidates
            if total_candidates > 0 else 0
        )
        highest_score = max((r.score for r in records if r.score is not None), default=0)
        lowest_score = min((r.score for r in records if r.score is not None), default=0)

        score_distribution = {
            '0-50': sum(1 for r in records if r.score is not None and r.score <= 50),
            '51-75': sum(1 for r in records if r.score is not None and 50 < r.score <= 75),
            '76-100': sum(1 for r in records if r.score is not None and r.score > 75),
        }

        return {
            'docs': records,
            'total_candidates': total_candidates,
            'total_passed': total_passed,
            'total_failed': total_failed,
            'average_score': average_score,
            'highest_score': highest_score,
            'lowest_score': lowest_score,
            'score_distribution': score_distribution,
            # 'department_summary': dict(department_summary),  # Pass to QWeb
        }
