from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from urllib.parse import quote_plus
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from dateutil.rrule import rrule, DAILY, WEEKLY, MONTHLY, YEARLY, MO, TU, WE, TH, FR, SA, SU


class InspectionVisit(models.Model):
    _name = 'inspection.visit'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Inspection Visit'
    _mail_post_access = 'read'
    _rec_name = 'target_entity'

    line_ids = fields.One2many(
        'inspection.visit.line',
        'visit_id',
        string="Visit Lines"
    )
    penalty_lines = fields.One2many(
        'penalty.visit.lines',
        'visit_id',
        string="Visit Lines"
    )

    violations_lines = fields.One2many(
        'violations.visit.lines',
        'visit_id',
        string="Visit Lines"
    )

    inspection_item_line_ids = fields.One2many(
        'inspection.item.line',
        'visit_id',
        string='Examination Items Lines'
    )

    start_date = fields.Datetime(
        string='Start Date'
    )

    end_date = fields.Datetime(
        string='End Date'
    )

    status = fields.Selection([
        ('new', 'New'),
        ('in_progress', 'In progress'),
        ('completed', 'Completed'),
        ('submitted', 'Submitted'),
    ], string='Status', default='new')


    attachment_ids = fields.Many2many(
        'ir.attachment',
        'inspection_visit_attachment_rel',
        'attachment_id',
        string='Attachments',
        help="Attachments related to this inspection visit"
    )

    notes = fields.Text(
        string="Notes"
    )

    target_entity = fields.Many2one(
        'res.partner',
        string='Target Entity Name'
    )

    name = fields.Char(
        related="target_entity.contact_address",
        store=True,
        string='Title',
        size=250
    )

    location = fields.Char(
        string="Location"
    )
    inspectors = fields.Many2many(
        'inspection.inspector',
        string="Inspectors",
    )
    visit_type = fields.Selection([
        ('adhoc', 'Adhoc'),
        ('scheduled', 'Scheduled')]
        , string="Visit Type", default='adhoc')

    plan_id = fields.Many2one(
        'inspection.plan',
        string='Inspection Plan'
    )

    inspection_type_id = fields.Many2many(
        'inspection.type',
        'inspection_visit_line_type_rel',
        'visit_line_id',
        'type_id',
        string="Inspection Type"
    )

    violations_id = fields.One2many('inspection.violations', 'visit_id', string='Inspection Violations')

    penalties_status = fields.Selection(
        string="Penalties status",
        selection=[('issued', 'Issued'),
                   ('paid', 'Paid'),
                   ('waived', 'Waived')],
        default='issued',
        help="Penalties status"
    )
    is_manager = fields.Boolean(compute='_compute_is_manager', store=False)

    inspectors_names = fields.Char(
        string="Inspectors Names",
        compute='_compute_inspectors_names'
    )
    latitude = fields.Float(string="Latitude", digits=(10, 6))
    longitude = fields.Float(string="Longitude", digits=(10, 6))

    is_recurring = fields.Boolean("Enable Recurrence", default=False)
    frequency_type = fields.Selection([
        ("daily", "Daily"),
        ("weekly", "Weekly"),
        ("monthly", "Monthly"),
        ("yearly", "Yearly"),
    ], string="Frequency")
    interval = fields.Integer("Repeat every", default=1)
    recurrence_details = fields.Selection([
        ('monday', 'Monday'),
        ('tuesday', 'Tuesday'),
        ('wednesday', 'Wednesday'),
        ('thursday', 'Thursday'),
        ('friday', 'Friday'),
        ('saturday', 'Saturday'),
        ('sunday', 'Sunday')
    ], string="Recurrence Details")
    starts_on = fields.Date('Starts On')
    ends = fields.Date('Ends')
    ends_condition = fields.Selection([
        ('after', 'After'),
        ('on_date', 'On a specific date')
    ], string="Ends", default='after')
    occurrences = fields.Integer(string="Occurrences", default=1)
    # Monthly Frequency Fields
    day_of_the_week = fields.Selection([
        ('first', 'First'),
        ('second', 'Second'),
        ('third', 'Third'),
        ('fourth', 'Fourth'),
        ('last', 'Last')
    ], string="Day of the week")
    day_of_the_month = fields.Integer(string="Day of the month", default=1)
    created_by_recurrence_rule = fields.Boolean(
        string="Created by Recurrence Rule",
        default=False
    )


    def _build_map_url(self):
        self.ensure_one()
        if self.latitude and self.longitude:
            return f"https://www.google.com/maps/search/?api=1&query={self.latitude},{self.longitude}"
        if self.location:
            return f"https://www.google.com/maps/search/?api=1&query={quote_plus(self.location)}"
        return False


    def action_open_map(self):
        self.ensure_one()
        url = self._build_map_url()
        if not url:
            raise UserError(_("No location or coordinates to open on the map."))
        return {
            'type': 'ir.actions.act_url',
            'url': url,
            'target': 'new',
        }


    def action_pick_on_map(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.client',
            'tag': 'open_geo_picker',
            'name': _('Select Location'),
            'context': {
                'res_model': self._name,
                'res_id': self.id,
                'default_latitude': self.latitude or 24.7136,
                'default_longitude': self.longitude or 46.6753,
            },
        }

    def _get_rrule_frequency(self):
        """Map Odoo frequency types to rrule frequency"""
        return {
            'daily': DAILY,
            'weekly': WEEKLY,
            'monthly': MONTHLY,
            'yearly': YEARLY,
        }

    def _get_rrule_weekday(self, day):
        """Map recurrence_details to rrule weekday"""
        if not day:
            return None
        clean_day = day.lower().strip()
        return {
            'monday': MO,
            'tuesday': TU,
            'wednesday': WE,
            'thursday': TH,
            'friday': FR,
            'saturday': SA,
            'sunday': SU,
        }.get(clean_day)

    def _get_rrule_byweekday(self):
        """Convert recurrence_details to rrule byweekday"""
        if not self.recurrence_details:
            return None
        return [self._get_rrule_weekday(self.recurrence_details)]

    def _get_rrule_byday(self):
        """Map day_of_the_week to rrule byday for monthly recurrence"""
        if not self.day_of_the_week or not self.recurrence_details:
            return None
        mapping = {
            'first': 1,
            'second': 2,
            'third': 3,
            'fourth': 4,
            'last': -1,
        }
        weekday = self._get_rrule_weekday(self.recurrence_details)
        if not weekday:
            return None
        return [weekday(mapping[self.day_of_the_week])]

    def _create_recurring_visits(self, today=None):
        # *****************************
        if today is None:
            today = fields.Date.today()
        # *****************************

        recurring_visits = self.search([
            ('is_recurring', '=', True),
            ('created_by_recurrence_rule', '=', False),
            '|', ('ends', '>=', today), ('ends', '=', False),
        ])

        for visit in recurring_visits:

            # 1. Basic validation
            if not all([visit.frequency_type, visit.interval, visit.starts_on]):
                continue

            # 2. Date/Time setup
            start_dt = fields.Date.from_string(visit.starts_on)
            end_dt = fields.Date.from_string(visit.ends) if visit.ends else None

            if end_dt and end_dt < start_dt:
                continue

            # Get time components safely
            start_time = visit.start_date.time() if visit.start_date else datetime.min.time()
            end_time = visit.end_date.time() if visit.end_date and visit.end_date != visit.start_date else (
                    datetime.combine(datetime.min, start_time) + timedelta(hours=1)).time()
            visit_duration = (
                    visit.end_date - visit.start_date) if visit.start_date and visit.end_date and visit.end_date != visit.start_date else timedelta(
                hours=1)

            # 3. Prepare rrule parameters
            rrule_params = {
                'freq': self._get_rrule_frequency().get(visit.frequency_type),
                'interval': visit.interval,
                'dtstart': start_dt,
            }

            if rrule_params['freq'] is None:
                continue

            # Recurrence end condition
            if visit.ends_condition == 'after' and visit.occurrences:
                rrule_params['count'] = visit.occurrences
            elif visit.ends_condition == 'on_date' and end_dt:
                rrule_params['until'] = end_dt

            # Monthly nth weekday handling
            if visit.frequency_type == 'monthly' and visit.day_of_the_week and visit.recurrence_details:
                start_month = start_dt + relativedelta(months=1)
                start_month = start_month.replace(day=1)
                weekday = self._get_rrule_weekday(visit.recurrence_details)
                if not weekday:
                    print(f"Warning: Invalid recurrence_details {visit.recurrence_details}")
                    continue
                mapping = {
                    'first': 1,
                    'second': 2,
                    'third': 3,
                    'fourth': 4,
                    'last': -1,
                }
                occurrence = mapping.get(visit.day_of_the_week)
                if not occurrence:
                    print(f"Warning: Invalid day_of_the_week {visit.day_of_the_week}")
                    continue

                # Calculate the specific occurrence of the weekday
                if occurrence > 0:
                    first_weekday = start_month + timedelta(days=(weekday.weekday - start_month.weekday()) % 7)
                    target_date = first_weekday + timedelta(days=7 * (occurrence - 1))
                else:  # last occurrence
                    next_month = start_month + relativedelta(months=1)
                    last_day = next_month - timedelta(days=1)
                    days_to_subtract = (last_day.weekday() - weekday.weekday) % 7
                    target_date = last_day - timedelta(days=days_to_subtract)
                rrule_params['freq'] = WEEKLY
                rrule_params['interval'] = 1
                rrule_params['dtstart'] = target_date
                rrule_params['byweekday'] = self._get_rrule_byweekday()

            elif visit.frequency_type == 'weekly' and visit.recurrence_details:
                byweekday = self._get_rrule_byweekday()
                if byweekday:
                    rrule_params['byweekday'] = byweekday
            elif visit.frequency_type == 'monthly':
                if visit.day_of_the_month > 0:
                    rrule_params['bymonthday'] = visit.day_of_the_month

            elif visit.frequency_type == 'daily':
                print(f"Daily recurrence with interval: {visit.interval}")
            elif visit.frequency_type == 'yearly':
                print(f"Yearly recurrence with interval: {visit.interval}")

            print(f"rrule_params for visit ID {visit.id}: {rrule_params}")

            # 4. Generate recurrence dates
            try:
                rule = rrule(**rrule_params)
            except Exception as e:
                print(f"Error generating rrule for visit ID {visit.id}: {str(e)}")
                continue

            # 5. Check existing visits
            existing_visit_dates = self.search([
                ('plan_id', '=', visit.plan_id.id),
                ('target_entity', '=', visit.target_entity.id),
                ('start_date', '!=', False),
                ('created_by_recurrence_rule', '=', True),
            ]).mapped(lambda v: fields.Date.to_string(v.start_date.date()) if v.start_date else None)
            existing_visit_dates = set([date for date in existing_visit_dates if date])
            print(f"Existing generated visit dates for visit ID {visit.id}: {existing_visit_dates}")

            # 6. Create new visits
            new_visits_vals = []
            for recurrence_date_dt in rule:
                recurrence_date = recurrence_date_dt.date()
                recurrence_date_str = fields.Date.to_string(recurrence_date)

                # *************************************************************************************

                # قبل التعديل كان:
                # if recurrence_date_str in existing_visit_dates or recurrence_date < today:
                #     continue

                # بعد التعديل:
                if recurrence_date_str in existing_visit_dates or recurrence_date < visit.starts_on:
                    continue

                # *************************************************************************************

                new_start_datetime = datetime.combine(recurrence_date, start_time)
                new_end_datetime = new_start_datetime + visit_duration

                new_visits_vals.append({
                    'plan_id': visit.plan_id.id,
                    'target_entity': visit.target_entity.id,
                    'name': visit.name,
                    'inspectors': [(6, 0, visit.inspectors.ids)],
                    'visit_type': 'scheduled',
                    'start_date': new_start_datetime,
                    'end_date': new_end_datetime,
                    'inspection_type_id': [(6, 0, visit.inspection_type_id.ids)],
                    'attachment_ids': [(6, 0, visit.attachment_ids.ids)],
                    'is_recurring': False,
                    'location': visit.location,
                    'latitude': visit.latitude,
                    'longitude': visit.longitude,
                    'notes': visit.notes,
                    'status': 'new',
                    'created_by_recurrence_rule': True,
                })

            if new_visits_vals:
                print(f"Creating {len(new_visits_vals)} new visits...")
                try:
                    self.create(new_visits_vals)
                    # Remove forced commit to avoid savepoint issues during tests
                except Exception as e:
                    print(f"Critical Error creating bulk visits for ID {visit.id}: {str(e)}")
            else:
                print(f"No new visits to create for ID {visit.id}.")

        print("Finished cron job for recurring visits")

    # best def _create_recurring_visits(self):
    #     """Creates new inspection visits based on existing recurring plans."""
    #     print("here")
    #     today = fields.Date.today()
    #     print(f"Running _create_recurring_visits at {fields.Datetime.now()}")
    #
    #     recurring_visits = self.search([
    #         ('is_recurring', '=', True),
    #         ('created_by_recurrence_rule', '=', False),
    #         '|', ('ends', '>=', today), ('ends', '=', False),
    #     ])
    #     print("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", recurring_visits)
    #
    #     for visit in recurring_visits:
    #         print(f"nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn")
    #         print(f"Processing visit ID {visit.id} ({visit.target_entity.name})")
    #
    #         # 1. Basic validation
    #         if not all([visit.frequency_type, visit.interval, visit.starts_on]):
    #             print(f"Skipping visit ID {visit.id}: Missing required fields.")
    #             continue
    #
    #         # 2. Date/Time setup
    #         start_dt = fields.Date.from_string(visit.starts_on)
    #         end_dt = fields.Date.from_string(visit.ends) if visit.ends else None
    #
    #         if end_dt and end_dt < start_dt:
    #             print(f"Skipping visit ID {visit.id}: End date is before start date.")
    #             continue
    #
    #         # Get time components
    #         start_time = visit.start_date.time() if visit.start_date else datetime.min.time()
    #         end_time = visit.end_date.time() if visit.end_date and visit.end_date != visit.start_date else (
    #                 datetime.combine(datetime.min, start_time) + timedelta(hours=1)).time()
    #         visit_duration = (
    #                 visit.end_date - visit.start_date) if visit.start_date and visit.end_date and visit.end_date != visit.start_date else timedelta(
    #             hours=1)
    #         print(f"Visit duration: {visit_duration}")
    #
    #         # 3. Prepare rrule parameters
    #         rrule_params = {
    #             'freq': self._get_rrule_frequency().get(visit.frequency_type),
    #             'interval': visit.interval,
    #             'dtstart': start_dt,
    #         }
    #
    #         if rrule_params['freq'] is None:
    #             print(f"Skipping visit ID {visit.id}: Invalid frequency {visit.frequency_type}")
    #             continue
    #
    #         # Recurrence end condition
    #         if visit.ends_condition == 'after' and visit.occurrences:
    #             rrule_params['count'] = visit.occurrences
    #         elif visit.ends_condition == 'on_date' and end_dt:
    #             rrule_params['until'] = end_dt + timedelta(days=1)
    #
    #         # Adjust for special case: monthly, specific day of the week, expecting weekly thereafter
    #         if visit.frequency_type == 'monthly' and visit.day_of_the_week and visit.recurrence_details:
    #             # Find the specified occurrence of the weekday in the next month
    #             start_month = start_dt + relativedelta(months=1)
    #             start_month = start_month.replace(day=1)
    #             weekday = self._get_rrule_weekday(visit.recurrence_details)
    #             if not weekday:
    #                 print(f"Warning: Invalid recurrence_details {visit.recurrence_details}")
    #                 continue
    #             mapping = {
    #                 'first': 1,
    #                 'second': 2,
    #                 'third': 3,
    #                 'fourth': 4,
    #                 'last': -1,
    #             }
    #             occurrence = mapping.get(visit.day_of_the_week)
    #             if not occurrence:
    #                 print(f"Warning: Invalid day_of_the_week {visit.day_of_the_week}")
    #                 continue
    #             # Calculate the specific occurrence of the weekday
    #             if occurrence > 0:
    #                 first_weekday = start_month + timedelta(days=(weekday.weekday - start_month.weekday()) % 7)
    #                 target_date = first_weekday + timedelta(days=7 * (occurrence - 1))
    #             else:  # last occurrence
    #                 next_month = start_month + relativedelta(months=1)
    #                 last_day = next_month - timedelta(days=1)
    #                 days_to_subtract = (last_day.weekday() - weekday.weekday) % 7
    #                 target_date = last_day - timedelta(days=days_to_subtract)
    #             rrule_params['freq'] = WEEKLY
    #             rrule_params['interval'] = 1
    #             rrule_params['dtstart'] = target_date
    #             rrule_params['byweekday'] = self._get_rrule_byweekday()
    #             print(
    #                 f"Adjusted to weekly on {visit.recurrence_details} starting from {visit.day_of_the_week} {visit.recurrence_details}: {target_date}")
    #         elif visit.frequency_type == 'weekly' and visit.recurrence_details:
    #             byweekday = self._get_rrule_byweekday()
    #             if byweekday:
    #                 rrule_params['byweekday'] = byweekday
    #                 print(f"rrule_params: {rrule_params}")
    #             else:
    #                 print(f"Warning: Invalid recurrence_details {visit.recurrence_details}")
    #         elif visit.frequency_type == 'monthly':
    #             if visit.day_of_the_month > 0:
    #                 rrule_params['bymonthday'] = visit.day_of_the_month
    #                 print(f"bymonthday: {rrule_params['bymonthday']}")
    #         elif visit.frequency_type == 'daily':
    #             print(f"Daily recurrence with interval: {visit.interval}")
    #         elif visit.frequency_type == 'yearly':
    #             print(f"Yearly recurrence with interval: {visit.interval}")
    #
    #         print(f"rrule_params for visit ID {visit.id}: {rrule_params}")
    #
    #         # 4. Generate recurrence dates
    #         try:
    #             rule = rrule(**rrule_params)
    #         except Exception as e:
    #             print(f"Error generating rrule for visit ID {visit.id}: {str(e)}")
    #             continue
    #
    #         # 5. Check existing visits
    #         existing_visit_dates = self.search([
    #             ('plan_id', '=', visit.plan_id.id),
    #             ('target_entity', '=', visit.target_entity.id),
    #             ('start_date', '!=', False),
    #             ('created_by_recurrence_rule', '=', True),
    #         ]).mapped(lambda v: fields.Date.to_string(v.start_date.date()) if v.start_date else None)
    #         existing_visit_dates = set([date for date in existing_visit_dates if date])
    #         print(f"Existing generated visit dates for visit ID {visit.id}: {existing_visit_dates}")
    #
    #         # 6. Create new visits
    #         new_visits_vals = []
    #         for recurrence_date_dt in rule:
    #             recurrence_date = recurrence_date_dt.date()
    #             recurrence_date_str = fields.Date.to_string(recurrence_date)
    #
    #             if recurrence_date_str in existing_visit_dates:
    #                 print(f"Skipping date {recurrence_date_str}: Duplicate")
    #                 continue
    #
    #             if recurrence_date < today:
    #                 print(f"Skipping date {recurrence_date_str}: In the past")
    #                 continue
    #
    #             new_start_datetime = datetime.combine(recurrence_date, start_time)
    #             new_end_datetime = new_start_datetime + visit_duration
    #
    #             new_visits_vals.append({
    #                 'plan_id': visit.plan_id.id,
    #                 'target_entity': visit.target_entity.id,
    #                 'name': visit.name,
    #                 'inspectors': [(6, 0, visit.inspectors.ids)],
    #                 'visit_type': 'scheduled',
    #                 'start_date': new_start_datetime,
    #                 'end_date': new_end_datetime,
    #                 'inspection_type_id': [(6, 0, visit.inspection_type_id.ids)],
    #                 'attachment_ids': [(6, 0, visit.attachment_ids.ids)],
    #                 'is_recurring': False,
    #                 'location': visit.location,
    #                 'latitude': visit.latitude,
    #                 'longitude': visit.longitude,
    #                 'notes': visit.notes,
    #                 'status': 'new',
    #                 'created_by_recurrence_rule': True,
    #             })
    #             print(f"Prepared to create visit for date {recurrence_date_str}")
    #
    #         if new_visits_vals:
    #             print(f"Creating {len(new_visits_vals)} new visits...")
    #             try:
    #                 self.create(new_visits_vals)
    #                 self._cr.commit()
    #                 print(f"Successfully created new recurring visits for visit ID {visit.id}.")
    #             except Exception as e:
    #                 print(f"Critical Error creating bulk visits for ID {visit.id}: {str(e)}")
    #         else:
    #             print(f"No new visits to create for ID {visit.id}.")
    #
    #     print("Finished cron job for recurring visits")

    # test worked def _create_recurring_visits(self):
    #     """Creates new inspection visits based on existing recurring plans."""
    #     today = fields.Date.today()
    #     recurring_visits = self.search([
    #         ('is_recurring', '=', True),
    #         '|', ('ends', '>=', today), ('ends', '=', False),
    #     ])
    #
    #     for visit in recurring_visits:
    #         if not all([visit.frequency_type, visit.interval, visit.starts_on]):
    #             print(f"Skipping visit ID {visit.id} ({visit.name}): Missing required fields")
    #             continue
    #
    #         # Convert dates to datetime
    #         start_dt = fields.Date.from_string(visit.starts_on)
    #         end_dt = fields.Date.from_string(visit.ends) if visit.ends else None
    #
    #         # Validate end date
    #         if end_dt and end_dt < start_dt:
    #             print(
    #                 f"Skipping visit ID {visit.id} ({visit.name}): End date {visit.ends} is before start date {visit.starts_on}")
    #             continue
    #
    #         # Get rrule frequency
    #         freq = self._get_rrule_frequency().get(visit.frequency_type)
    #         if freq is None:
    #             print(f"Skipping visit ID {visit.id} ({visit.name}): Invalid frequency {visit.frequency_type}")
    #             continue
    #
    #         # Get time components from original start_date and end_date (if available)
    #         start_time = visit.start_date.time() if visit.start_date else datetime.min.time()
    #         end_time = visit.end_date.time() if visit.end_date else None
    #
    #         # Prepare rrule parameters
    #         rrule_params = {
    #             'freq': freq,
    #             'interval': visit.interval,
    #             'dtstart': start_dt,
    #         }
    #
    #         # Handle ends_condition
    #         if visit.ends_condition == 'after' and visit.occurrences:
    #             rrule_params['count'] = visit.occurrences
    #         elif visit.ends_condition == 'on_date' and end_dt:
    #             rrule_params['until'] = end_dt
    #
    #         # Handle weekly recurrence with specific days
    #         if visit.frequency_type == 'weekly' and visit.recurrence_details:
    #             byweekday = visit._get_rrule_byweekday()
    #             if byweekday:
    #                 rrule_params['byweekday'] = byweekday
    #             else:
    #                 print(
    #                     f"Skipping visit ID {visit.id} ({visit.name}): Invalid recurrence_details {visit.recurrence_details}")
    #                 continue
    #
    #         # Handle monthly recurrence with day_of_the_week and day_of_the_month
    #         if visit.frequency_type == 'monthly':
    #             if visit.day_of_the_week and visit.recurrence_details:
    #                 byday = self._get_rrule_byday()
    #                 if byday:
    #                     rrule_params['byday'] = byday
    #             elif visit.day_of_the_month:
    #                 rrule_params['bymonthday'] = visit.day_of_the_month
    #
    #         # Handle yearly recurrence (on starts_on date)
    #         if visit.frequency_type == 'yearly':
    #             rrule_params['bymonth'] = start_dt.month
    #             rrule_params['bymonthday'] = start_dt.day
    #
    #         # Log rrule parameters
    #         print(f"rrule_params for visit ID {visit.id} ({visit.name}): {rrule_params}")
    #
    #         # Generate recurrence dates
    #         try:
    #             rule = rrule(**rrule_params)
    #             print(f"rule for visit ID {visit.id}: {str(rule)}")
    #         except Exception as e:
    #             print(f"Error generating rrule for visit ID {visit.id} ({visit.name}): {str(e)}")
    #             continue
    #
    #         # Check existing visits to avoid duplicates, excluding the original recurring visit
    #         existing_visit_dates = self.search([
    #             ('plan_id', '=', visit.plan_id.id),
    #             ('target_entity', '=', visit.target_entity.id),
    #             ('start_date', '!=', False),
    #             ('is_recurring', '=', False),
    #         ]).mapped(lambda v: fields.Date.to_string(v.start_date.date()) if v.start_date else None)
    #         existing_visit_dates = [date for date in existing_visit_dates if date]
    #
    #         # Create new visits for each recurrence date
    #         for recurrence_date in rule:
    #             recurrence_date_str = fields.Date.to_string(recurrence_date.date())
    #             if recurrence_date_str in existing_visit_dates:
    #                 print(f"Skipping date {recurrence_date_str} for visit ID {visit.id}: Duplicate")
    #                 continue
    #
    #             # Prepare new visit values
    #             new_visit_vals = {
    #                 'plan_id': visit.plan_id.id,
    #                 'target_entity': visit.target_entity.id,
    #                 'name': visit.name,
    #                 'inspectors': [(6, 0, visit.inspectors.ids)],
    #                 'visit_type': visit.visit_type,
    #                 'start_date': visit.start_date,
    #                 'end_date': visit.end_date,
    #                 'inspection_type_id': [(6, 0, visit.inspection_type_id.ids)],
    #                 'attachment_ids': [(6, 0, visit.attachment_ids.ids)],
    #                 'is_recurring': False,
    #                 'location': visit.location,
    #                 'latitude': visit.latitude,
    #                 'longitude': visit.longitude,
    #                 'notes': visit.notes,
    #                 'status': 'new',
    #                 'created_by_recurrence_rule': True,
    #             }
    #             print("dddddddddddddddddddddddddddddddddddd",new_visit_vals)
    #
    #             # if end_dt and end_time:
    #             #     new_visit_vals['end_date'] = datetime.combine(end_dt, end_time)
    #             #     print("ggggggggggggggggggggggggggggggggggg",new_visit_vals['end_date'])
    #             # elif visit.end_date:
    #             #     new_visit_vals['end_date'] = visit.end_date
    #             #     print ("new visit",new_visit_vals['end_date'])
    #             print("vals",new_visit_vals)
    #             # Create new visit
    #             new_visit = self.create(new_visit_vals)
    #             self._cr.commit()
    #             print(
    #                 f"Created a new recurring visit ID {new_visit.id} ({new_visit.name}) for date {recurrence_date_str}")

    @api.model
    def _run_recurring_visits_cron(self):
        """Cron job to generate recurring visits"""
        print("Starting cron job for recurring visits")
        self._create_recurring_visits()
        print("Finished cron job for recurring visits")

    @api.depends('inspectors')
    def _compute_inspectors_names(self):
        for visit in self:
            names = []
            for inspector in visit.inspectors:
                if inspector.name and inspector.name.name:
                    names.append(inspector.name.name)
            visit.inspectors_names = ', '.join(names)

    @api.depends('status')
    def _compute_is_manager(self):
        self.is_manager = self.env.user.has_group('control_inspection_management.group_inspection_manager')

    def action_send_email(self):
        self.ensure_one()

        if not self.target_entity.email:
            raise UserError(_("Target entity email is required"))

        if not self.env.user.email:
            raise UserError(
                _("Your user account does not have an email address. Please add an email address to your user profile before sending the email."))

        template = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1')
        if not template:
            raise UserError(_("The email template is not found. Please check the configuration."))

        start_date = self.start_date.strftime("%Y-%m-%d %H:%M") if self.start_date else "N/A"

        template_context = {
            'start_date': start_date,
        }

        attachment_ids = []

        for attachment in self.attachment_ids:
            attachment_data = {

                'name': attachment.name,

                'datas': attachment.datas,

                'res_model': 'inspection.visit',

                'res_id': self.id,

            }

            attachment_ids.append((0, 0, attachment_data))

        template.with_context(**template_context).send_mail(

            self.id,

            force_send=True,

            email_values={'attachment_ids': attachment_ids} if attachment_ids else {}

        )

        self.message_post(body=_("Email sent to {}").format(self.target_entity.email))
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Report sent successfully!'),
                'type': 'success',
                'next': {'type': 'ir.actions.act_window_close'},
            }
        }

    def action_print_report(self):
        return self.env.ref('control_inspection_management.visit_details_report').report_action(self)

    @api.model
    def create(self, vals):
        record = super(InspectionVisit, self).create(vals)
        record._update_inspection_items()
        record.fill_combined_info()
        return record

    def fill_combined_info(self):
        for visit in self:
            if not visit.line_ids:
                self.env['inspection.visit.line'].create({
                    'visit_id': visit.id,
                    'inspectors': visit.inspectors.ids,
                    'name': visit.name,
                    'location': visit.location,
                    'start_date': visit.start_date,
                    'end_date': visit.end_date,
                    'target_entity': visit.target_entity.id,
                    'inspection_type_id': visit.inspection_type_id.ids,
                    'visit_type': visit.visit_type,
                })

            if visit.violations_id:
                penalties = visit.violations_id.mapped('related_penalties')
                for penalty in penalties:
                    self.env['penalty.visit.lines'].create({
                        'visit_id': visit.id,
                        'penalties_id': penalty.id,
                        'amount': penalty.amount,
                    })

    def _update_inspection_items(self):
        """Update examination items based on selected inspection types"""
        for visit in self:
            visit.inspection_item_line_ids.unlink()
            all_items = visit.inspection_type_id.mapped('item_ids')
            for item in all_items:
                self.env['inspection.item.line'].create({
                    'visit_id': visit.id,
                    'name': item.id,
                    'is_mandatory': item.is_mandatory
                })

    def write(self, vals):
        if 'inspection_item_line_ids' in vals and not self.env.context.get('ignore_item_check'):
            for command in vals['inspection_item_line_ids']:
                if command[0] == 1 and isinstance(command[2], dict):
                    update_vals = command[2]
                    for key in update_vals.keys():
                        if key != 'response':
                            raise UserError(
                                _("You are not allowed to manually edit the examination items. They are automatically generated based on the inspection type."))
        if self.status in ['completed', 'submitted']:
            if self.is_manager:
                allowed_fields = {'violations_lines', 'penalty_lines', 'message_follower_ids', 'activity_ids',
                                  'message_ids', 'status'}
                for key in vals.keys():
                    if key not in allowed_fields:
                        raise UserError(_("You cannot edit this visit after it has been submitted or completed."))
            else:
                raise UserError(_("You cannot edit this visit after it has been submitted or completed"))

        result = super(InspectionVisit, self).write(vals)

        if 'inspection_type_id' in vals:
            self._update_inspection_items()

        if 'violations_lines' in vals:
            for visit in self:
                all_penalties = visit.violations_lines.mapped('violation_id.related_penalties')
                existing_penalties = visit.penalty_lines.mapped('penalties_id')

                penalties_to_add = all_penalties - existing_penalties
                for penalty in penalties_to_add:
                    self.env['penalty.visit.lines'].create({
                        'visit_id': visit.id,
                        'penalties_id': penalty.id,
                        'amount': penalty.amount,
                        'status': 'issued'
                    })

                penalties_to_remove = existing_penalties - all_penalties
                if penalties_to_remove:
                    visit.penalty_lines.filtered(
                        lambda l: l.penalties_id in penalties_to_remove
                    ).unlink()

        return result

    # @api.model_create_multi
    # def create(self, vals_list):
    #     recs = super().create(vals_list)
    #     for rec in recs:
    #         rec.attachment_ids.update({
    #             'res_model': self._name,
    #             'res_id': rec.id,
    #         })
    #         rec._update_inspection_items()
    #     return recs

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            print(f"Creating InspectionVisit with vals: {vals}")
        recs = super().create(vals_list)
        for rec in recs:
            rec.attachment_ids.update({
                'res_model': self._name,
                'res_id': rec.id,
            })
            rec._update_inspection_items()
            rec.fill_combined_info()
        return recs

    def action_start_visit(self):
        for rec in self:
            if rec.status == "in_progress":
                raise ValidationError(_("The visit is already in progress."))
            if rec.status == "completed":
                raise ValidationError(_("You cannot restart a completed visit."))
            rec.status = "in_progress"

    def action_end_visit(self):
        for rec in self:
            if rec.status == "in_progress":
                mandatory_items_without_response = rec.inspection_item_line_ids.filtered(
                    lambda line: line.is_mandatory and not line.response
                )

                if mandatory_items_without_response:
                    item_names = ", ".join(mandatory_items_without_response.mapped("name.name"))

                    if self.env.user.lang == 'ar_001':
                        message = _("يرجى ملء التقييم للعناصر الإلزامية التالية: {}").format(item_names)
                    else:
                        message = _("Please fill out the item response for the following mandatory items: {}").format(
                            item_names)

                    raise ValidationError(message)

                rec.status = "completed"

    def action_submit_visit(self):
        for rec in self:
            rec.status = 'submitted'

    def unlink(self):
        for visit in self:
            if visit.status in ['in_progress', 'completed']:
                raise UserError(_("You cannot delete a visit that is not in 'New' status."))
        return super(InspectionVisit, self).unlink()

    def action_open_inspection_plan(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'res_model': 'inspection.plan',
            'res_id': self.plan_id.id,
            'view_mode': 'form',
            'target': 'current',
        }

    @api.constrains('name', 'target_entity')
    def _check_name_constraints(self):
        for record in self:
            if not record.target_entity or not record.target_entity.contact_address:
                raise ValidationError(
                    _("The 'Title' field is required. Please ensure the selected partner has a 'Contact Address' filled out.")
                )

            if not record.name:
                raise ValidationError(
                    _("The 'Title' field cannot be empty.")
                )

            if len(record.name) > 250:
                raise ValidationError(
                    _("The name field cannot exceed 250 characters.")
                )

    @api.constrains('start_date', 'end_date')
    def _check_date_order(self):
        for record in self:
            if record.start_date and record.end_date and record.start_date > record.end_date:
                raise ValidationError("End Date must be greater than or equal to Start Date.")

    @api.constrains('name', 'target_entity', 'start_date', 'end_date')
    def _validate_all_fields(self):
        for record in self:
            error_messages = []

            if not record.name or not isinstance(record.name, str):
                error_messages.append(_("Title: Invalid data format"))
            elif not record.name:
                error_messages.append(_("Title: Cannot be empty"))
            elif len(record.name) > 250:
                error_messages.append(_("Title: Cannot exceed 250 characters"))

            if not record.target_entity:
                error_messages.append(_("Target Entity: Cannot be empty"))
            else:
                if not record.target_entity.name:
                    error_messages.append(_("Target Entity: Name cannot be empty"))
                elif len(record.target_entity.name) > 250:
                    error_messages.append(_("Target Entity: Name cannot exceed 250 characters"))

            try:
                if record.start_date:
                    fields.Datetime.from_string(record.start_date)
                if record.end_date:
                    fields.Datetime.from_string(record.end_date)
            except Exception:
                error_messages.append(_("Date fields: Invalid format (use YYYY-MM-DD HH:MM:SS)"))

            if record.start_date and record.end_date and record.start_date > record.end_date:
                error_messages.append(_("End Date must be after Start Date"))

            if error_messages:
                full_message = _(
                    "One or more fields contain invalid data. Please review and correct:\n\n"
                ) + "\n".join(f"- {msg}" for msg in error_messages)
                raise ValidationError(full_message)


class InspectionVisitLine(models.Model):
    _name = 'inspection.visit.line'
    _description = 'Inspection Visit Line'

    visit_id = fields.Many2one(
        'inspection.visit',
        string="Inspection Visit",
        ondelete="cascade"
    )
    plan_id = fields.Many2one(
        'inspection.plan',
        string="Inspection Plan",
        related='visit_id.plan_id',
        ondelete="cascade"
    )
    target_entity = fields.Many2one('res.partner', string='Target Entity Name', required=True)
    location = fields.Char(string="Location")
    inspectors = fields.Many2many(
        'inspection.inspector',
        string="Inspectors",
        required=True
    )

    name = fields.Char(
        string='Title',
        required=True,
        size=250
    )

    start_date = fields.Datetime(
        string='Start Date',
        required=True
    )

    end_date = fields.Datetime(
        string='End Date',
        required=True
    )
    visit_type = fields.Selection([
        ('adhoc', 'Adhoc'),
        ('scheduled', 'Scheduled')],
        string="Visit Type", required=True, default='adhoc')
    attachment_ids = fields.Many2many(
        'ir.attachment',
        string='Attachments',
        help="Attachments"
    )
    inspection_type_id = fields.Many2many(
        'inspection.type',
        'visit_line_type_rel',
        'visit_line_id',
        'type_id',
        required=True,
        string="Inspection Type"
    )


class PenaltyVisitLines(models.Model):
    _name = 'penalty.visit.lines'
    _description = 'Penalty Visit Lines'

    visit_id = fields.Many2one(
        'inspection.visit',
        string="Inspection Visit",
        ondelete="cascade"
    )
    amount = fields.Integer(
        string="Amount"
    )

    penalties_id = fields.Many2one(
        "inspection.penalties",
        string='Inspection Penalties'
    )
    status = fields.Selection(selection=[
        ('issued', 'Issued'),
        ('paid', 'Paid'),
        ('waived', 'Waived')],
        string="Status",
        default='issued',
        help="Penalty status"
    )
    parent_status = fields.Selection(
        related='visit_id.status',
        string="Parent Status",
        readonly=True
    )

    parent_is_manager = fields.Boolean(
        related='visit_id.is_manager',
        string="Is Manager",
        readonly=True
    )

    @api.model
    def create(self, vals):
        if 'visit_id' in vals and 'penalties_id' in vals:
            visit_id = vals['visit_id']
            penalties_id = vals['penalties_id']

            visit = self.env['inspection.visit'].browse(visit_id)

            related_violations = visit.violations_lines.filtered(
                lambda v: penalties_id in v.violation_id.related_penalties.ids
            )

            if not related_violations:
                raise UserError(
                    _("You are not allowed to manually modify the penalty. It is automatically generated based on the violation selected on this visit."))

        return super(PenaltyVisitLines, self).create(vals)

    def write(self, vals):
        if 'penalties_id' in vals:
            for record in self:
                visit = record.visit_id

                related_violations = visit.violations_lines.filtered(
                    lambda v: vals['penalties_id'] in v.violation_id.related_penalties.ids
                )

                if not related_violations:
                    raise UserError(
                        _("The penalty being updated is not related to the current violation on this visit."))

        return super(PenaltyVisitLines, self).write(vals)


class ViolationsVisitLines(models.Model):
    _name = 'violations.visit.lines'
    _description = 'Violations Visit Lines'

    visit_id = fields.Many2one(
        'inspection.visit',
        string="Inspection Visit",
        ondelete="cascade"
    )

    violation_id = fields.Many2one(
        'inspection.violations',
        string="Violation",
        required=True
    )

    date = fields.Date(
        string="Date",
        readonly=False
    )

    violations_status = fields.Selection([
        ('open', 'Open'),
        ('resolved', 'Resolved'),
    ], default='open',
        string="Violation Status")
    checked_item_id = fields.Many2one('inspection.item', string="Checked Item")
    parent_status = fields.Selection(
        related='visit_id.status',
        string="Parent Status",
        readonly=True
    )

    parent_is_manager = fields.Boolean(
        related='visit_id.is_manager',
        string="Is Manager",
        readonly=True
    )

    @api.model
    def create(self, vals):
        record = super(ViolationsVisitLines, self).create(vals)

        if record.violation_id and record.visit_id:
            penalties = record.violation_id.related_penalties
            for penalty in penalties:
                existing_penalty = self.env['penalty.visit.lines'].search([
                    ('visit_id', '=', record.visit_id.id),
                    ('penalties_id', '=', penalty.id)
                ])

                if not existing_penalty:
                    self.env['penalty.visit.lines'].create({
                        'visit_id': record.visit_id.id,
                        'penalties_id': penalty.id,
                        'status': 'issued'
                    })

        return record

    def unlink(self):
        for line in self:
            if line.visit_id.status in ['completed', 'submitted']:
                raise UserError(_("You cannot delete violation lines from a completed or submitted visit."))
        return super(ViolationsVisitLines, self).unlink()


class InspectionItemsLines(models.Model):
    _name = "inspection.item.line"
    _description = "Inspection Items Lines"

    visit_id = fields.Many2one(
        'inspection.visit',
        string="Inspection Visit",
    )
    name = fields.Many2one('inspection.item', string='Inspection item')
    is_mandatory = fields.Boolean(related='name.is_mandatory', string="Is Mandatory")
    response = fields.Selection(
        [('not_applicable', 'Not Applicable'),
         ('not_achieved', 'Not Achieved'),
         ('partially_achieved', 'Partially Achieved'),
         ('largely_achieved', 'Largely achieved'),
         ('fully_achieved', 'Fully achieved')
         ],
        string="Response"
    )
    score = fields.Float(related='name.score', string="Score (%)", digits=(3, 2))
