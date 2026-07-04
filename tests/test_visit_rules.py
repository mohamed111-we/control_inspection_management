from odoo.tests.common import TransactionCase, tagged
from odoo import fields
from datetime import datetime, date, timedelta

@tagged('at_install', 'post_install', 'cron_recurring_visits')
class TestRecurringVisitsCron(TransactionCase):

    def setUp(self):
        super(TestRecurringVisitsCron, self).setUp()
        # Create partner
        self.partner = self.env['res.partner'].create({
            'name': 'Test Partner',
            'contact_address': 'Test Address',
        })

        # Create inspection type (description is required)
        self.inspection_type = self.env['inspection.type'].create({
            'inspection_type_name': 'Test Type',
            'description': 'Test Type Description',
        })

        # Create inspection item linked to inspection type
        self.inspection_item = self.env['inspection.item'].create({
            'name': 'Test Item',
            'inspection_type_id': self.inspection_type.id,
        })

        # Link inspection_items back to inspection_type
        self.inspection_type.write({
            'inspection_items': [(6, 0, [self.inspection_item.id])],
        })

        # Create inspection plan
        today = fields.Date.today()
        self.inspection_plan = self.env['inspection.plan'].create({
            'name': f'Test Plan {fields.Datetime.now()}',
            'start_date': datetime.combine(today, datetime.min.time()) + timedelta(hours=17),
            'end_date': datetime.combine(today + timedelta(days=30), datetime.min.time()) + timedelta(hours=17),
            'visit_type': 'scheduled',
            'inspection_type_id': self.inspection_type.id,
        })

        # Create inspector
        partner = self.env['res.partner'].create({'name': 'Test Inspector'})
        self.inspector = self.env['inspection.inspector'].create({'name': partner.id})

    def _run_cron_with_mocked_date(self, visit, today=None):
        # اليوم الافتراضي هو اليوم الحالي إذا لم يُمرر
        today = today or fields.Date.today()
        visit._create_recurring_visits(today=today)

    # ===============================================
    def test_1_duplicate_prevention(self):
        # إنشاء زيارة موجودة مسبقًا (محاولة تكرار)
        existing_visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': fields.Datetime.now(),
            'end_date': fields.Datetime.now() + timedelta(hours=1),
            'is_recurring': False,
            'created_by_recurrence_rule': True,
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        # إنشاء زيارة متكررة
        visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': fields.Datetime.now(),
            'end_date': fields.Datetime.now() + timedelta(hours=1),
            'is_recurring': True,
            'frequency_type': 'daily',
            'interval': 1,
            'starts_on': fields.Date.today(),
            'ends': fields.Date.today() + timedelta(days=1),
            'ends_condition': 'on_date',
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        # شغل Cron مباشرة بدون savepoint
        visit._create_recurring_visits()  # لا تمرر أي argument

        # البحث عن الزيارات المتكررة التي تم إنشاؤها
        recurring_visits = self.env['inspection.visit'].search([
            ('plan_id', '=', self.inspection_plan.id),
            ('target_entity', '=', self.partner.id),
            ('created_by_recurrence_rule', '=', True),
        ])

        # تواريخ متوقعة بعد منع التكرار
        expected_dates = [
            fields.Date.to_string(fields.Date.today()),
            fields.Date.to_string(fields.Date.today() + timedelta(days=1))
        ]
        actual_dates = [fields.Date.to_string(v.start_date.date()) for v in recurring_visits]

        # التأكد من عدد الزيارات وتواريخها
        self.assertEqual(len(recurring_visits), len(expected_dates),
                         "Cron job did not prevent duplicate visits correctly.")
        self.assertEqual(sorted(actual_dates), sorted(expected_dates),
                         "Duplicate prevention visit dates are incorrect.")

    # ===============================================
    def test_2_yearly_recurrence(self):
        """Test yearly recurrence generation."""
        visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': datetime(2025, 9, 29, 17, 0, 0),
            'end_date': datetime(2025, 9, 29, 18, 0, 0),
            'is_recurring': True,
            'frequency_type': 'yearly',
            'interval': 1,
            'starts_on': date(2025, 9, 29),
            'ends': date(2027, 9, 29),
            'ends_condition': 'on_date',
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        self._run_cron_with_mocked_date(visit, today=date(2025, 9, 29))

        recurring_visits = self.env['inspection.visit'].search([
            ('plan_id', '=', self.inspection_plan.id),
            ('target_entity', '=', self.partner.id),
            ('created_by_recurrence_rule', '=', True),
        ])

        expected_dates = ['2025-09-29', '2026-09-29', '2027-09-29']
        actual_dates = [fields.Date.to_string(v.start_date.date()) for v in recurring_visits]

        self.assertEqual(len(recurring_visits), len(expected_dates), "Incorrect number of yearly recurring visits.")
        self.assertEqual(sorted(actual_dates), sorted(expected_dates), "Yearly visit dates are incorrect.")

    # ===============================================
    def test_3_end_date_validation(self):
        """Visits with invalid end date should not be created."""
        visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': datetime(2025, 9, 29, 17, 0, 0),
            'end_date': datetime(2025, 9, 29, 18, 0, 0),
            'is_recurring': True,
            'frequency_type': 'daily',
            'interval': 1,
            'starts_on': date(2025, 9, 29),
            'ends': date(2025, 9, 28),
            'ends_condition': 'on_date',
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        self._run_cron_with_mocked_date(visit)

        recurring_visits = self.env['inspection.visit'].search([
            ('plan_id', '=', self.inspection_plan.id),
            ('target_entity', '=', self.partner.id),
            ('created_by_recurrence_rule', '=', True),
        ])

        self.assertEqual(len(recurring_visits), 0, "Cron job created visits for invalid end date.")

    # ===============================================
    def test_4_daily_recurrence(self):
        """Test daily recurrence."""
        visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': datetime(2025, 9, 29, 17, 0, 0),
            'end_date': datetime(2025, 9, 29, 18, 0, 0),
            'is_recurring': True,
            'frequency_type': 'daily',
            'interval': 1,
            'starts_on': date(2025, 9, 29),
            'ends': date(2025, 10, 3),
            'ends_condition': 'on_date',
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        self._run_cron_with_mocked_date(visit)

        recurring_visits = self.env['inspection.visit'].search([
            ('plan_id', '=', self.inspection_plan.id),
            ('target_entity', '=', self.partner.id),
            ('created_by_recurrence_rule', '=', True),
        ])

        expected_dates = ['2025-09-29', '2025-09-30', '2025-10-01', '2025-10-02', '2025-10-03']
        actual_dates = [fields.Date.to_string(v.start_date.date()) for v in recurring_visits]

        self.assertEqual(len(recurring_visits), len(expected_dates), "Incorrect number of daily recurring visits.")
        self.assertEqual(sorted(actual_dates), sorted(expected_dates), "Daily visit dates are incorrect.")

        for v in recurring_visits:
            self.assertEqual(v.start_date.time().strftime('%H:%M:%S'), '17:00:00', "Daily visit start time incorrect.")
            self.assertEqual(v.end_date.time().strftime('%H:%M:%S'), '18:00:00', "Daily visit end time incorrect.")
            self.assertFalse(v.is_recurring, "Generated visits should not be recurring.")
            self.assertTrue(v.created_by_recurrence_rule, "Generated visits should be marked as created by recurrence rule.")

    # ===============================================
    def test_5_weekly_recurrence(self):
        """Test weekly recurrence on Mondays."""
        visit = self.env['inspection.visit'].create({
            'plan_id': self.inspection_plan.id,
            'target_entity': self.partner.id,
            'start_date': datetime(2025, 9, 29, 17, 0, 0),
            'end_date': datetime(2025, 9, 29, 18, 0, 0),
            'is_recurring': True,
            'frequency_type': 'weekly',
            'interval': 1,
            'starts_on': date(2025, 9, 29),
            'ends': date(2025, 10, 27),
            'ends_condition': 'on_date',
            'recurrence_details': 'monday',
            'inspectors': [(6, 0, [self.inspector.id])],
            'inspection_type_id': [(6, 0, [self.inspection_type.id])],
        })

        self._run_cron_with_mocked_date(visit)

        recurring_visits = self.env['inspection.visit'].search([
            ('plan_id', '=', self.inspection_plan.id),
            ('target_entity', '=', self.partner.id),
            ('created_by_recurrence_rule', '=', True),
        ])

        expected_dates = ['2025-09-29', '2025-10-06', '2025-10-13', '2025-10-20', '2025-10-27']
        actual_dates = [fields.Date.to_string(v.start_date.date()) for v in recurring_visits]

        self.assertEqual(len(recurring_visits), len(expected_dates), "Incorrect number of weekly recurring visits.")
        self.assertEqual(sorted(actual_dates), sorted(expected_dates), "Weekly visit dates are incorrect.")

        for v in recurring_visits:
            self.assertEqual(v.start_date.weekday(), 0, "Weekly visit not on Monday.")
            self.assertEqual(v.start_date.time().strftime('%H:%M:%S'), '17:00:00', "Weekly visit start time incorrect.")
            self.assertEqual(v.end_date.time().strftime('%H:%M:%S'), '18:00:00', "Weekly visit end time incorrect.")
            self.assertFalse(v.is_recurring, "Generated visits should not be recurring.")
            self.assertTrue(v.created_by_recurrence_rule, "Generated visits should be marked as created by recurrence rule.")
