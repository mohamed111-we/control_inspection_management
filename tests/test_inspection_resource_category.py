from odoo.tests.common import TransactionCase,tagged
from odoo.exceptions import ValidationError


@tagged('post_install', '-at_install', 'resource_category')
class TestResourceCategory(TransactionCase):

    def setUp(self):
        super(TestResourceCategory, self).setUp()

    def test_1_create_category_without_parent(self):
        category = self.env['inspection.resource.category'].create({
            'name': 'Main Category'
        })
        self.assertEqual(category.complete_name, 'Main Category')

    def test_2_create_category_with_parent(self):
        parent = self.env['inspection.resource.category'].create({
            'name': 'Parent Category'
        })
        self.env.cr.flush()

        child = self.env['inspection.resource.category'].create({
            'name': 'Child Category',
            'parent_id': parent.id
        })
        self.assertEqual(child.complete_name, 'Parent Category / Child Category')
