from odoo.tests.common import TransactionCase, tagged
from odoo.exceptions import ValidationError


@tagged('post_install', '-at_install', 'inspection_resource')
class TestInspectionResource(TransactionCase):

    def setUp(self):
        super(TestInspectionResource, self).setUp()
        self.category = self.env['inspection.resource.category'].create({
            'name': 'Test Category'
        })
        self.sub_category = self.env['inspection.resource.category'].create({
            'name': 'Test Sub Category',
            'parent_id': self.category.id
        })

    def test_1_create_resource_default_serial_and_status(self):
        resource = self.env['inspection.resource'].create({
            'name': 'Resource 1',
            'category_id': self.category.id,
            'sub_category_id': self.sub_category.id,
        })

        self.assertNotEqual(resource.asset_serial, 'New')
        self.assertEqual(resource.status, 'available')
        self.assertEqual(resource.name, 'Resource 1')
        self.assertEqual(resource.category_id, self.category)
        self.assertEqual(resource.sub_category_id, self.sub_category)


    def test_2_create_with_asset_serial(self):
        resource = self.env['inspection.resource'].create({
            'name': 'Resource 2',
            'category_id': self.category.id,
            'sub_category_id': self.sub_category.id,
            'asset_serial': 'AS123'
        })
        self.assertEqual(resource.asset_serial, 'AS123')
