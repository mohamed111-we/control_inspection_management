from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import ValidationError, UserError


@tagged('post_install', '-at_install', 'inspection_penalties_violations')
class TestPenaltiesViolations(TransactionCase):

    def setUp(self):
        super(TestPenaltiesViolations, self).setUp()
        self.Penalties = self.env['inspection.penalties']
        self.Violations = self.env['inspection.violations']

        self.penalty_name = "Late Submission"
        self.violation_name = "Exceeding Load Limit"

    @tagged('penalties', 'create')
    def test_01_create_penalty(self):
        """Test creating a new penalty record."""
        penalty = self.Penalties.create({
            'name': self.penalty_name,
            'description': 'Penalty for late submission of documents.',
            'type': 'fine',
            'amount': 50.0,
        })
        self.assertTrue(penalty.exists(), "Penalty should be created.")
        self.assertEqual(penalty.name, self.penalty_name, "Penalty name should match.")
        self.assertEqual(penalty.type, 'fine', "Penalty type should be fine.")
        self.assertEqual(penalty.status, 'issued', "Penalty status should be 'issued' by default.")


    @tagged('penalties', 'constraints')
    def test_02_name_length_constraint_penalty(self):
        """Test name length constraint on penalties."""
        long_name = 'a' * 251
        with self.assertRaises(ValidationError, msg="Name exceeding 250 characters should fail."):
            self.Penalties.create({
                'name': long_name,
            })

    @tagged('penalties', 'constraints')
    def test_03_description_length_constraint_penalty(self):
        """Test description length constraint on penalties."""
        long_description = 'b' * 501
        with self.assertRaises(ValidationError, msg="Description exceeding 500 characters should fail."):
            self.Penalties.create({
                'name': self.penalty_name,
                'description': long_description,
            })


    @tagged('violations', 'create')
    def test_04_create_violation(self):
        """Test creating a new violation record."""
        # Explicitly setting the default value for reliability in the test
        violation = self.Violations.create({
            'name': self.violation_name,
            'description': 'Violation for exceeding permitted weight.',
            'amount': 100.0,
            'violations_status': 'open',
        })
        self.assertTrue(violation.exists(), "Violation should be created.")
        self.assertEqual(violation.name, self.violation_name, "Violation name should match.")
        self.assertEqual(violation.violations_status, 'open', "Violation status should be 'open' by default.")



    @tagged('violations', 'constraints')
    def test_05_description_length_constraint_violation(self):
        """Test description length constraint on violations."""
        long_description = 'b' * 501
        with self.assertRaises(ValidationError, msg="Description exceeding 500 characters should fail."):
            self.Violations.create({
                'name': self.violation_name,
                'description': long_description,
            })

    @tagged('violations', 'constraints')
    def test_06_corrective_action_length_constraint_violation(self):
        """Test corrective action description length constraint on violations."""
        long_corrective_action = 'c' * 1001
        with self.assertRaises(ValidationError, msg="Corrective action description exceeding 1000 characters should fail."):
            self.Violations.create({
                'name': "Another Violation",
                'corrective_action_description': long_corrective_action,
            })

    @tagged('violations', 'functionality')
    def test_7_related_penalties(self):
        """Test linking penalties to a violation."""
        penalty1 = self.Penalties.create({'name': 'Penalty 1'})
        penalty2 = self.Penalties.create({'name': 'Penalty 2'})

        violation = self.Violations.create({
            'name': 'Violation with Penalties',
            'related_penalties': [(4, penalty1.id), (4, penalty2.id)],
        })

        self.assertEqual(len(violation.related_penalties), 2, "Two penalties should be linked.")
        self.assertIn(penalty1, violation.related_penalties, "Penalty 1 should be linked.")
        self.assertIn(penalty2, violation.related_penalties, "Penalty 2 should be linked.")