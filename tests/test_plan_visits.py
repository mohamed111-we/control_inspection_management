from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import ValidationError, UserError
from datetime import datetime, timedelta
import base64


@tagged('post_install', '-at_install', 'inspection_plan_and_visit')
class TestInspectionManagement(TransactionCase):

    def setUp(self):
        super(TestInspectionManagement, self).setUp()
        self.InspectionPlan = self.env['inspection.plan']
        self.InspectionVisit = self.env['inspection.visit']
        self.InspectionVisitLine = self.env['inspection.visit.line']
        self.Violations = self.env['inspection.violations']
        self.Penalties = self.env['inspection.penalties']
        self.PenaltyVisitLines = self.env['penalty.visit.lines']
        self.ViolationsVisitLines = self.env['violations.visit.lines']

        self.test_partner = self.env['res.partner'].create({
            'name': 'Test Entity',
            'street': '123 Odoo Street',
            'city': 'Test City',
            'zip': '12345',
            'country_id': self.env.ref('base.be').id,
        })
        self.test_inspector = self.env['inspection.inspector'].create({
            'name': self.env['res.partner'].create({'name': 'Test Inspector'}).id
        })
        self.test_inspection_type = self.env['inspection.type'].create({
            'inspection_type_name': 'Test Type',
            'description': 'Description',
            'item_ids': [(0, 0, {'name': 'Test Item', 'is_mandatory': True})]
        })

        self.valid_start_date = datetime.now() + timedelta(days=1)
        self.valid_end_date = datetime.now() + timedelta(days=2)
        self.past_date = datetime.now() - timedelta(days=1)
        self.pdf_content = base64.b64encode(b'%PDF-1.4\n1 0 obj\nendobj\n')
        self.word_content = base64.b64encode(b'\xde\xc0\xad\xde')
        self.image_content = base64.b64encode(b'aGVsbG8gd29ybGQ=')
        self.invalid_content = base64.b64encode(b'some text')
        self.long_name = 'a' * 251
        self.long_description = 'b' * 501

        self.test_penalty = self.Penalties.create({'name': 'Test Penalty', 'type': 'fine', 'amount': 100})
        self.test_violation = self.Violations.create({
            'name': 'Test Violation',
            'related_penalties': [(4, self.test_penalty.id)]
        })
        self.test_violation_no_penalties = self.Violations.create({
            'name': 'Violation No Penalties'
        })

        manager_group = self.env.ref('control_inspection_management.group_inspection_manager')
        self.manager_user = self.env['res.users'].create({
            'name': 'Test Manager',
            'login': 'test_manager',
            'email': 'manager@test.com',
            'groups_id': [(4, manager_group.id)]
        }).sudo()

    def test_create_inspection_plan(self):
        """Test creating a new inspection plan."""
        plan = self.InspectionPlan.create({
            'name': 'My First Plan',
            'description': 'A plan for testing.',
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
            'visit_type': 'scheduled',
            'inspection_type_id': self.test_inspection_type.id,
        })
        self.assertTrue(plan, "Plan should be created successfully.")
        self.assertEqual(plan.status, 'new', "Default status should be 'new'.")

    def test_plan_name_uniqueness(self):
        """Test unique name constraint on plans."""
        self.InspectionPlan.create({
            'name': 'Unique Plan',
            'description': 'Desc.',
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
        })
        with self.assertRaises(ValidationError, msg="Duplicate plan name should raise a ValidationError."):
            self.InspectionPlan.create({
                'name': 'Unique Plan',
                'description': 'Desc.',
                'start_date': self.valid_start_date,
                'end_date': self.valid_end_date,
            })

    def test_plan_date_constraints(self):
        """Test date order and future date constraints on plans."""
        # Test start date in the past
        with self.assertRaises(ValidationError, msg="Start date must be today or in the future."):
            self.InspectionPlan.create({
                'name': 'Invalid Date Plan 1',
                'description': 'Desc.',
                'start_date': self.past_date,
                'end_date': self.valid_end_date,
            })
        with self.assertRaises(ValidationError, msg="End date must be after start date."):
            self.InspectionPlan.create({
                'name': 'Invalid Date Plan 2',
                'description': 'Desc.',
                'start_date': self.valid_end_date,
                'end_date': self.valid_start_date,
            })

    def test_plan_attachment_type(self):
        """Test attachment file type constraint."""
        Attachment = self.env['ir.attachment']
        with self.assertRaises(ValidationError, msg="Invalid file type should be rejected."):
            self.InspectionPlan.create({
                'name': 'Plan with Invalid Attachments',
                'description': 'Desc.',
                'start_date': self.valid_start_date,
                'end_date': self.valid_end_date,
                'attachment_ids': [(0, 0, {
                    'name': 'invalid.txt',
                    'datas': self.invalid_content,
                    'mimetype': 'text/plain',
                })]
            })

    def test_create_inspection_visit(self):
        """Test creating a new inspection visit."""
        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'inspectors': [(6, 0, [self.test_inspector.id])],
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
        })
        self.assertTrue(visit, "Visit should be created successfully.")
        self.assertEqual(visit.status, 'new', "Default status should be 'new'.")
        self.assertEqual(visit.name, self.test_partner.contact_address, "Related name field should be populated.")

    def test_visit_state_transitions(self):
        """Test the state transition buttons."""
        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'inspectors': [(6, 0, [self.test_inspector.id])],
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
        })
        visit.action_start_visit()
        self.assertEqual(visit.status, 'in_progress', "Status should change to 'in_progress'.")
        with self.assertRaises(ValidationError, msg="Cannot restart an in-progress visit."):
            visit.action_start_visit()

        visit.inspection_type_id = [(6, 0, [self.test_inspection_type.id])]
        self.env['inspection.item.line'].create({
            'visit_id': visit.id,
            'name': self.test_inspection_type.item_ids.id,
            'is_mandatory': True,
            'response': 'fully_achieved',
        })

        visit.action_end_visit()
        self.assertEqual(visit.status, 'completed', "Status should change to 'completed'.")

        visit.action_submit_visit()
        self.assertEqual(visit.status, 'submitted', "Status should change to 'submitted'.")

    def test_visit_unlink_constraint(self):
        """Test the unlink constraint on visit status."""
        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'inspectors': [(6, 0, [self.test_inspector.id])],
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
        })
        self.assertTrue(visit.unlink(), "Unlinking a new visit should succeed.")

        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'inspectors': [(6, 0, [self.test_inspector.id])],
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
            'status': 'in_progress',
        })
        with self.assertRaises(UserError, msg="Cannot unlink an in-progress visit."):
            visit.unlink()

        visit.status = 'completed'
        with self.assertRaises(UserError, msg="Cannot unlink a completed visit."):
            visit.unlink()

    def test_write_updates_penalty_lines(self):
        """Test that writing to violations_id updates penalty lines correctly."""
        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'inspectors': [(6, 0, [self.test_inspector.id])],
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
        })

        visit.write({'violations_lines': [(0, 0, {'violation_id': self.test_violation.id})]})
        self.assertEqual(len(visit.penalty_lines), 1,
                         "Adding a violation with a penalty should create one penalty line.")
        self.assertEqual(visit.penalty_lines.penalties_id, self.test_penalty,
                         "The penalty line should be linked to the correct penalty.")

        visit.write({'violations_lines': [(0, 0, {'violation_id': self.test_violation_no_penalties.id})]})
        self.assertEqual(len(visit.penalty_lines), 1,
                         "Adding a violation without a penalty should not create a new penalty line.")

        violation_line = visit.violations_lines.filtered(lambda l: l.violation_id == self.test_violation)
        visit.write({'violations_lines': [(2, violation_line.id)]})
        self.assertEqual(len(visit.penalty_lines), 0,
                         "Removing the violation should unlink its associated penalty line.")

    def test_non_manager_edit_submitted_visit(self):
        """Test that a non-manager cannot edit a submitted visit."""
        visit = self.InspectionVisit.create({
            'target_entity': self.test_partner.id,
            'start_date': self.valid_start_date,
            'end_date': self.valid_end_date,
            'status': 'submitted',
        })

        with self.assertRaises(UserError, msg="Non-manager should not be able to edit a submitted visit."):
            visit.write({'notes': 'Test note from inspector'})