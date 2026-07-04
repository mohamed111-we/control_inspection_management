from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import ValidationError, UserError


@tagged('post_install', '-at_install', 'inspection_type')
class TestInspectionType(TransactionCase):

    def setUp(self):
        super(TestInspectionType, self).setUp()
        self.InspectionType = self.env['inspection.type']
        self.InspectionItem = self.env['inspection.item']
        self.InspectionHistory = self.env['inspection.history']

        self.inspection_type_name_1 = "Test Inspection Type"
        self.inspection_type_name_2 = "Another Test Type"
        self.inspection_item_vals_1 = {'name': 'Item 1', 'display_type': 'line_item', 'score': 50}
        self.inspection_item_vals_2 = {'name': 'Item 2', 'display_type': 'line_item', 'score': 60}
        self.inspection_item_vals_section = {'name': 'Section 1', 'display_type': 'line_section'}

    ## Test Cases for `inspection.type` model

    @tagged('inspection_type', 'create')
    def test_01_create_inspection_type(self):
        """Test creating a new inspection type with items."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': self.inspection_type_name_1,
            'description': 'A simple inspection type for testing.',
            'inspection_items': [
                (0, 0, self.inspection_item_vals_1),
                (0, 0, self.inspection_item_vals_2),
            ]
        })
        self.assertTrue(inspection_type.exists(), "Inspection type should be created.")
        self.assertEqual(len(inspection_type.inspection_items), 2, "Two inspection items should be created.")
        self.assertEqual(inspection_type.inspection_type_name, self.inspection_type_name_1, "Name should match.")


    @tagged('inspection_type', 'constraints')
    def test_02_inspection_items_required(self):
        """Test that inspection items are required."""
        with self.assertRaises(ValidationError, msg="Creating a type without items should fail."):
            self.InspectionType.create({
                'inspection_type_name': self.inspection_type_name_2,
                'description': 'Another description',
                'inspection_items': False
            })

    @tagged('inspection_type', 'constraints')
    def test_03_minimum_score_constraint(self):
        """Test the required minimum score constraint."""
        with self.assertRaises(ValidationError, msg="Score above 100% should fail."):
            self.InspectionType.create({
                'inspection_type_name': "Score Test Type",
                'description': "Test score constraints",
                'apply_scoring': True,
                'required_minimum_score': 101.0,
                'inspection_items': [(0, 0, self.inspection_item_vals_1)]
            })
        with self.assertRaises(ValidationError, msg="Score below 0% should fail."):
            self.InspectionType.create({
                'inspection_type_name': "Score Test Type 2",
                'description': "Test score constraints",
                'apply_scoring': True,
                'required_minimum_score': -10.0,
                'inspection_items': [(0, 0, self.inspection_item_vals_1)]
            })


    @tagged('inspection_item', 'create')
    def test_04_create_inspection_item(self):
        """Test that a new inspection item creates history."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Type with Items",
            'description': 'Description',
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        history = self.InspectionHistory.search([('inspection_type_id', '=', inspection_type.id)])
        self.assertEqual(len(history), 1, "A history record should be created.")
        self.assertIn("A new item has been added", history.change_description, "History description should be correct.")

    @tagged('inspection_item', 'constraints')
    def test_05_score_constraint(self):
        """Test the score constraint on inspection items."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Item Score Type",
            'description': "Testing item scores",
            'apply_scoring': True,
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        with self.assertRaises(ValidationError, msg="Item score above 100% should fail."):
            inspection_type.inspection_items[0].write({'score': 101.0})
        with self.assertRaises(ValidationError, msg="Item score below 0% should fail."):
            inspection_type.inspection_items[0].write({'score': -1.0})

    @tagged('inspection_item', 'constraints')
    def test_06_total_score_constraint(self):
        """Test the total score constraint on inspection items."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Total Score Test",
            'description': "Test sum of scores",
            'apply_scoring': True,
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        with self.assertRaises(ValidationError, msg="Total score should not exceed 100%."):
            inspection_type.write({'inspection_items': [
                (0, 0, {'name': 'Item 3', 'display_type': 'line_item', 'score': 51}),
            ]})

    @tagged('inspection_item', 'unlink')
    def test_07_unlink_creates_history(self):
        """Test that deleting an item creates a history record."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Unlink Test",
            'description': 'Description',
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        item_to_delete = inspection_type.inspection_items[0]
        item_to_delete.unlink()
        history = self.InspectionHistory.search([('inspection_type_id', '=', inspection_type.id)])
        self.assertEqual(len(history), 2, "A history record should be created upon deletion.")
        self.assertIn("has been deleted", history[-1].change_description, "History description should be correct.")

    @tagged('inspection_item', 'write')
    def test_08_write_creates_history(self):
        """Test that writing to an item creates a history record."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Write Test",
            'description': 'Description',
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        item = inspection_type.inspection_items[0]
        item.write({'name': 'Updated Item 1'})
        history = self.InspectionHistory.search([('inspection_type_id', '=', inspection_type.id)])
        self.assertIn("has been changed from Item 1 to Updated Item 1", history[-1].change_description,
                      "History should reflect name change.")

        item.write({'is_mandatory': True})
        history = self.InspectionHistory.search([('inspection_type_id', '=', inspection_type.id)])
        self.assertIn("Is Mandatory changed from False to True", history[-1].change_description,
                      "History should reflect a boolean change.")

    @tagged('inspection_item', 'user_error')
    def test_9_change_display_type_raises_error(self):
        """Test that changing the display_type raises a UserError."""
        inspection_type = self.InspectionType.create({
            'inspection_type_name': "Type Change Test",
            'description': 'Description',
            'inspection_items': [(0, 0, self.inspection_item_vals_1)]
        })
        item = inspection_type.inspection_items[0]
        with self.assertRaises(UserError, msg="Changing display type should raise a UserError."):
            item.write({'display_type': 'line_section'})