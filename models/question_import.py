from odoo import models, fields, api
from odoo.exceptions import ValidationError
import base64
import csv
import io
import logging

_logger = logging.getLogger(__name__)


class QuestionImport(models.Model):
    _name = "question.import"
    _description = "Question Import"

    name = fields.Char(string="Import Name", required=True)
    exam_type = fields.Selection([
        ('recruitment', 'Recruitment'),
        ('promotion', 'Promotion'),
    ], string="Exam Type", required=True)

    job_grade = fields.Selection([
        ('junior', 'Junior'),
        ('mid', 'Mid-Level'),
        ('senior', 'Senior'),
        ('executive', 'Executive')
    ], string="Job Grade")

    job_role = fields.Selection([
        ('acc', 'Accountant'),
        ('it', 'IT'),
        ('secretary', 'Secretary')
    ], string="Job Role")

    exam_file_ids = fields.One2many('exam.management.file', 'question_import_id', string="Upload Question Files")
    question_ids = fields.Many2many('exam.question', string="Imported Questions")
    
    state = fields.Selection([
        ('draft', 'Draft'),
        ('imported', 'Imported'),
    ], string="Status", default='draft')

    def import_questions(self):
        for record in self:
            questions_to_import = []
            questions_to_link = []

            for exam_file in record.exam_file_ids:
                file_content = base64.b64decode(exam_file.file_data)
                file_io = io.StringIO(file_content.decode('utf-8'))
                reader = csv.reader(file_io)
                next(reader, None)  # Skip header

                for row in reader:
                    if len(row) < 2:
                        continue

                    question_text = row[0].strip()
                    question_type = row[1].strip()

                    question_data = {
                        'name': question_text,
                        'question_type': question_type,
                        'exam_type': record.exam_type,
                        'job_grade': record.job_grade,
                        'job_role': record.job_role,
                    }
                    
                    # Handle fields from CSV if available, otherwise use defaults from record
                    if len(row) > 7 and row[7].strip():  # Exam Type
                        csv_exam_type = row[7].strip().lower()
                        if csv_exam_type in ['recruitment', 'promotion']:
                            question_data['exam_type'] = csv_exam_type
                    
                    if len(row) > 8 and row[8].strip():  # Job Grade
                        csv_job_grade = row[8].strip().lower()
                        if csv_job_grade in ['junior', 'mid', 'senior', 'executive']:
                            question_data['job_grade'] = csv_job_grade
                    
                    if len(row) > 9 and row[9].strip():  # Job Role
                        csv_job_role = row[9].strip().lower()
                        if csv_job_role in ['acc', 'it', 'secretary']:
                            question_data['job_role'] = csv_job_role
                    
                    # Handle Mark field if available (column 11, 0-indexed)
                    if len(row) > 11 and row[11].strip():
                        try:
                            mark = float(row[11].strip())
                            question_data['mark'] = mark
                        except ValueError:
                            # If mark is not a valid number, use default
                            question_data['mark'] = 1.0
                    else:
                        question_data['mark'] = 1.0

                    if question_type == 'multiple_choice':
                        if len(row) > 6:
                            # Convert lowercase answer to uppercase to match model field
                            correct_answer = row[6].strip().upper()
                            question_data.update({
                                'option_a': row[2].strip(),
                                'option_b': row[3].strip(),
                                'option_c': row[4].strip(),
                                'option_d': row[5].strip(),
                                'correct_answer': correct_answer,
                            })
                        else:
                            raise ValidationError("Multiple choice questions require at least 7 columns.")

                    elif question_type == 'true_false':
                        if len(row) > 6:
                            question_data['true_false_answer'] = row[6].strip()
                        else:
                            raise ValidationError("True/False questions require a correct answer in column 7.")

                    elif question_type == 'essay':
                        if len(row) > 6:
                            question_data['essay_answer'] = row[6].strip()

                    else:
                        raise ValidationError(f"Unknown question type: {question_type}")

                    question = self.env['exam.question'].create(question_data)
                    questions_to_link.append(question.id)

            if questions_to_link:
                record.question_ids = [(6, 0, questions_to_link)]
                record.state = 'imported'

            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': 'Success',
                    'message': f'{len(questions_to_link)} questions imported successfully!',
                    'type': 'success',
                }
            }
