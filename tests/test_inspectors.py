from odoo.tests.common import TransactionCase, tagged

@tagged('post_install', '-at_install', 'inspection_inspector')
class TestInspectors(TransactionCase):
    def setUp(self):
        super(TestInspectors, self).setUp()

        self.test_department = self.env['hr.department'].create({
            'name': 'Test Department',
        })

        self.test_partner_is_employee = self.env['res.partner'].create({
            'name': 'Test Inspector',
        })

        self.test_employee = self.env['hr.employee'].create({
            'name': 'Test Inspector',
            'department_id': self.test_department.id,
            'work_contact_id': self.test_partner_is_employee.id,
            'active': True,
        })

        self.test_partner_not_employee = self.env['res.partner'].create({
            'name': 'Regular Contact',
        })

    @tagged('inspectors', 'compute')
    def test_01_compute_department_id(self):
        """Test that the department_id is correctly computed based on the name field."""
        inspector = self.env['inspection.inspector'].create({
            'name': self.test_partner_is_employee.id,
        })

        inspector._compute_department_id()

        self.assertEqual(inspector.department_id.id, self.test_department.id,
                         "The department_id should be set to the employee's department.")

        inspector_no_employee = self.env['inspection.inspector'].create({
            'name': self.test_partner_not_employee.id,
        })

        inspector_no_employee._compute_department_id()

        self.assertFalse(inspector_no_employee.department_id,
                         "The department_id should be False for a partner without an employee.")

    @tagged('inspectors', 'onchange')
    def test_02_onchange_name(self):
        """Test the onchange method for the name field."""
        inspector = self.env['inspection.inspector'].create({
            'name': self.test_partner_not_employee.id,
        })

        self.assertFalse(inspector.department_id,
                         "The department_id should be False initially for a partner without an employee.")

        inspector.write({'name': self.test_partner_is_employee.id})

        inspector._compute_department_id()

        self.assertEqual(inspector.department_id.id, self.test_department.id,
                         "The department_id should be updated after changing the name to an employee.")