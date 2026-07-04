from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime
from urllib.parse import quote_plus
from datetime import datetime, timedelta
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
    ], string="Recurrence Details", multiple=True)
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


    def _get_rrule_frequency(self):
        """Map Odoo frequency types to rrule frequency"""
        return {
            'daily': DAILY,
            'weekly': WEEKLY,
            'monthly': MONTHLY,
            'yearly': YEARLY,
        }

    def _create_recurring_visits(self):
        """Creates new inspection visits based on existing recurring plans."""
        today = fields.Date.today()
        # Find all visits marked as recurring that haven't ended yet
        recurring_visits = self.search([
            ('is_recurring', '=', True),
            ('ends', '>=', today),
        ])
        print("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",recurring_visits)

        for visit in recurring_visits:
            if not all([visit.frequency_type, visit.interval, visit.starts_on, visit.ends]):
                print("dddddddddddddddddddddddddddd",recurring_visits)
                continue  # Skip if required fields are missing

            # Convert dates to datetime
            start_dt = fields.Date.from_string(visit.starts_on)
            end_dt = fields.Date.from_string(visit.ends)

            # Get rrule frequency
            freq = self._get_rrule_frequency().get(visit.frequency_type)
            if not freq:
                continue  # Skip if invalid frequency

            # Calculate duration of the visit (if applicable)
            duration = False
            if visit.start_date and visit.end_date:
                duration = visit.end_date - visit.start_date

            # Generate recurrence dates
            rule = rrule(
                freq=freq,
                interval=visit.interval,
                dtstart=start_dt,
                until=end_dt
            )

            # Check existing visits to avoid duplicates
            existing_visit_dates = self.search([
                ('plan_id', '=', visit.plan_id.id),
                ('target_entity', '=', visit.target_entity.id),
                ('start_date', '!=', False),
            ]).mapped(lambda v: fields.Date.to_string(v.start_date.date()))

            # Create new visits for each recurrence date
            for recurrence_date in rule:
                recurrence_date_str = fields.Date.to_string(recurrence_date.date())
                if recurrence_date.date() <= start_dt or recurrence_date.date() < today:
                    continue  # Skip past dates or the initial visit date
                if recurrence_date_str in existing_visit_dates:
                    continue  # Skip if a visit already exists for this date

                # Prepare new visit values
                new_visit_vals = {
                    'plan_id': visit.plan_id.id,
                    'target_entity': visit.target_entity.id,
                    'name': visit.name,
                    'inspectors': [(6, 0, visit.inspectors.ids)],
                    'visit_type': visit.visit_type,
                    'start_date': datetime.combine(recurrence_date.date(), datetime.min.time()),
                    'inspection_type_id': [(6, 0, visit.inspection_type_id.ids)],
                    'attachment_ids': [(6, 0, visit.attachment_ids.ids)],
                    'is_recurring': False,  # New visits shouldn't trigger recurrence
                    'location': visit.location,
                    'latitude': visit.latitude,
                    'longitude': visit.longitude,
                    'notes': visit.notes,
                    'status': 'new',
                }
                print("nnssssssssssssssssssssss",new_visit_vals)

                # Set end_date if duration exists
                if duration:
                    new_visit_vals['end_date'] = new_visit_vals['start_date'] + duration

                # Create new visit
                new_visit = self.create(new_visit_vals)
                self._cr.commit()  # Commit to ensure each visit is saved
                print(f"Created a new recurring visit: {new_visit.name} for date {recurrence_date_str}")

    @api.model
    def _run_recurring_visits_cron(self):
        print("nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn")
        """Cron job to generate recurring visits"""
        self._create_recurring_visits()

    # @api.model
    # def _create_recurring_visits(self):
    #     print("here")
    #     """
    #     Creates new inspection visits based on existing recurring plans.
    #     This method will be called by an Odoo cron job.
    #     """
    #     today = datetime.date.today()
    #     # Find all visits marked as recurring that haven't ended yet
    #     recurring_visits = self.search([
    #         ('is_recurring', '=', True),
    #         ('ends', '>=', today)
    #     ])
    #     print("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",recurring_visits)
    #
    #     for visit in recurring_visits:
    #         print("nnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnnn")
    #         # Check if a new visit needs to be created
    #         last_visit_date = visit.starts_on
    #         next_visit_date = last_visit_date
    #         print("last_visit_date",last_visit_date)
    #         print("next_visit_date",next_visit_date)
    #
    #
    #         # Calculate the date for the next visit based on the frequency and interval
    #         if visit.frequency_type == 'daily':
    #             print("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")
    #             next_visit_date += datetime.timedelta(days=visit.interval)
    #         elif visit.frequency_type == 'weekly':
    #             next_visit_date += datetime.timedelta(weeks=visit.interval)
    #         elif visit.frequency_type == 'monthly':
    #             # This is more complex, consider using a library like dateutil for robust logic
    #             next_visit_date = next_visit_date.replace(day=1) + datetime.timedelta(days=32)
    #             next_visit_date = next_visit_date.replace(day=visit.starts_on.day)
    #         elif visit.frequency_type == 'yearly':
    #             next_visit_date = next_visit_date.replace(year=next_visit_date.year + visit.interval)
    #
    #         if next_visit_date == today and  last_visit_date == today:
    #             print("next_visit_date")
    #             # Create a copy of the current visit record
    #             new_visit = visit.create({
    #                 'starts_on': next_visit_date,
    #                 'is_recurring': True,  # Keep it recurring
    #                 'target_entity': self.target_entity,
    #                 'name': self.name,
    #                 'location': self.location,
    #                 'latitude': self.latitude,
    #                 'inspectors': self.inspectors,
    #                 'longitude': self.longitude,
    #                 'visit_type': self.visit_type,
    #                 'inspection_type_id': self.inspection_type_id,
    #                 'plan_id': self.plan_id,
    #                 'start_date': self.start_date,
    #                 'end_date': self.end_date,
    #             })
    #             print("mmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmmm",new_visit)
    #             # Log the creation of the new visit
    #             print("Created a new recurring visit: %s", new_visit.name)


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

    # def action_print_report(self):
    #     self.ensure_one()
    #     # Debug: Log the record and context
    #     print("Debug: Method Called: action_print_report")
    #     print("Debug: Record ID:", self.id)
    #     print("Debug: Record Data:", self.read()[0])
    #     print("Debug: Inspection Items:", self.inspection_item_line_ids.read())
    #     print("Debug: Violations:", self.violations_lines.read())
    #     print("Debug: Penalties:", self.penalty_lines.read())
    #     print("Debug: Attachments:", self.attachment_ids.read())
    #
    #     template_id = False
    #     if self.inspection_type_id:
    #         inspection_type_with_template = self.inspection_type_id.filtered(lambda t: t.output_template).sudo()
    #         if inspection_type_with_template:
    #             template_id = inspection_type_with_template[0].output_template
    #             print("Debug: Selected Template:", template_id.name, template_id.body_html)
    #         else:
    #             template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                        raise_if_not_found=False).sudo()
    #             print("Debug: Fallback Template:", template_id.name if template_id else "None")
    #     else:
    #         template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                    raise_if_not_found=False).sudo()
    #         print("Debug: Default Template:", template_id.name if template_id else "None")
    #
    #     if not template_id:
    #         raise UserError(_("No report template found. Please select a template in the Inspection Type settings."))
    #
    #     # Prepare the context for the report
    #     visit = self.env['inspection.visit'].browse(self.id).sudo()
    #     context = {
    #         'active_model': 'inspection.visit',
    #         'active_id': self.id,
    #         'active_ids': [self.id],
    #         'template_id': template_id.id,
    #         'lang': self.env.user.lang or 'en_US',
    #         'object': visit,
    #         'safe': True,
    #     }
    #     print("Debug: Report Context:", {k: v if k != 'object' else v.id for k, v in context.items()})
    #
    #     # Call the report with the correct context
    #     report = self.env.ref('control_inspection_management.visit_details_report').sudo()
    #     print("Debug: Report Action:", report.name, report.report_name)
    #     return report.with_context(**context).report_action(self)





    # def action_print_report(self):
    #     print("ssssssssssssssssssssssssssssssssssssssssss")
    #     self.ensure_one()
    #
    #     # 1. Get the template from the first associated inspection type
    #     template_id = False
    #     if self.inspection_type_id:
    #         print("9999999999999999999999999999999999999999999999999999")
    #         # Find the first inspection type that has a valid output template
    #         inspection_type_with_template = self.inspection_type_id.filtered(lambda t: t.output_template)
    #         print("template selected",inspection_type_with_template)
    #         if inspection_type_with_template:
    #             template_id = inspection_type_with_template[0].output_template
    #             print("vvvvvvvvvvvvvvvvvvvvvvvvvvvvvvv",template_id)
    #         else:
    #             # Fallback to the default template if no specific template is found
    #             template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                        raise_if_not_found=False)
    #             print("defualt")
    #     else:
    #         # If no inspection type is linked, use the default template
    #         template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                    raise_if_not_found=False)
    #         print("77777777777777777777777777777777777777777777777")
    #
    #     if not template_id:
    #         raise UserError(_("No report template found. Please select a template in the Inspection Type settings."))
    #         print("gggggggggggggggggggggggggggggggg")
    #
    #     # 2. Prepare the data to be passed to the report action
    #     report_data = {
    #         'doc_ids': [self.id],
    #         'doc_model': 'inspection.visit',
    #         'template_id': template_id,
    #     }
    #     print("report data",report_data)
    #
    #     # 3. Return the report action, passing the prepared data
    #     return {
    #         'type': 'ir.actions.report',
    #         'report_name': 'control_inspection_management.report_inspection_visit',
    #         'report_type': 'qweb-pdf',
    #         'context': {
    #             'active_model': 'inspection.visit',
    #             'active_ids': [self.id],
    #             'data': report_data,
    #         },
    #     }
    #     print("we passed")

    # @api.constrains('name')
    # def _check_unique_name(self):
    #     for record in self:
    #         existing_record = self.search([('name', '=', record.name), ('id', '!=', record.id)], limit=1)
    #         if existing_record:
    #             raise ValidationError(_("The same visit name already exists. Please use a unique name."))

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

    @api.model_create_multi
    def create(self, vals_list):
        recs = super().create(vals_list)
        for rec in recs:
            rec.attachment_ids.update({
                'res_model': self._name,
                'res_id': rec.id,
            })
            rec._update_inspection_items()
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
                raise UserError(_("You are not allowed to manually modify the penalty. It is automatically generated based on the violation selected on this visit."))

        return super(PenaltyVisitLines, self).create(vals)

    def write(self, vals):
        if 'penalties_id' in vals:
            for record in self:
                visit = record.visit_id

                related_violations = visit.violations_lines.filtered(
                    lambda v: vals['penalties_id'] in v.violation_id.related_penalties.ids
                )

                if not related_violations:
                    raise UserError(_("The penalty being updated is not related to the current violation on this visit."))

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
    score = fields.Float(related='name.score',string="Score (%)", digits=(3, 2))
