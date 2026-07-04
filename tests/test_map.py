# -*- coding: utf-8 -*-
from odoo.tests import common, tagged
from odoo.exceptions import UserError
from unittest.mock import patch
from urllib.parse import quote_plus


@tagged('map_functionality', 'post_install')
class TestMapFunctionality(common.TransactionCase):

    def setUp(self):
        super(TestMapFunctionality, self).setUp()

        # Create test partner
        self.partner = self.env['res.partner'].create({
            'name': 'Test Entity',
            'street': 'Test Street',
            'city': 'Test City',
            'country_id': self.env.ref('base.sa').id,
        })

        self.visit = self.env['inspection.visit'].create({
            'target_entity': self.partner.id,
            'location': 'Riyadh, Saudi Arabia',
            'latitude': 24.7136,
            'longitude': 46.6753
        })

    def test_build_map_url_with_coordinates(self):
        """Test building map URL with coordinates"""
        url = self.visit._build_map_url()
        expected_url = "https://www.google.com/maps/search/?api=1&query=24.7136,46.6753"
        self.assertEqual(url, expected_url)