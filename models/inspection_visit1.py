from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime

class InspectionVisit(models.Model):
    _name = 'inspection.visit'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Inspection Visit'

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
        string='Attachments'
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
        # Your existing code for sending emails remains unchanged
        # It's good practice to refactor to a common method if the logic becomes repetitive

        # Determine which template to use, prioritizing the one from inspection_type_id
        template_to_use = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
                                       raise_if_not_found=False)
        if self.inspection_type_id:
            print("hjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjjj")
            # Get the first available output template
            template_from_type = self.inspection_type_id.mapped('output_template').filtered(
                lambda t: t.model_id.model == 'inspection.visit')
            if template_from_type:
                template_to_use = template_from_type[0]
                print("466666666666666666666666666666666666666666666667")
            elif not template_to_use:
                raise UserError(
                    _("No report template is configured for this inspection type and the default template is not found."))

        if not template_to_use:
            raise UserError(
                _("The email template is not found. Please check the configuration or the inspection type."))

        if not self.target_entity.email:
            raise UserError(_("Target entity email is required"))

        if not self.env.user.email:
            raise UserError(
                _("Your user account does not have an email address. Please add an email address to your user profile before sending the email."))

        # This part assumes your existing email sending logic is correct
        template_context = {'start_date': self.start_date.strftime("%Y-%m-%d %H:%M") if self.start_date else "N/A"}
        attachment_ids = [
            (0, 0, {'name': att.name, 'datas': att.datas, 'res_model': 'inspection.visit', 'res_id': self.id}) for att
            in self.attachment_ids]

        template_to_use.with_context(**template_context).send_mail(
            self.id,
            force_send=True,
            email_values={'attachment_ids': attachment_ids} if attachment_ids else {}
        )
        print(77777777777777777777777777777777777777,template_to_use)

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
    #         inspection_type_with_template = self.inspection_type_id.filtered(lambda t: t.output_template)
    #         if inspection_type_with_template:
    #             template_id = inspection_type_with_template[0].output_template
    #             print("Debug: Selected Template:", template_id.name, template_id.body_html)
    #         else:
    #             template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                        raise_if_not_found=False)
    #             print("Debug: Fallback Template:", template_id.name if template_id else "None")
    #     else:
    #         template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
    #                                    raise_if_not_found=False)
    #         print("Debug: Default Template:", template_id.name if template_id else "None")
    #
    #     if not template_id:
    #         raise UserError(_("No report template found. Please select a template in the Inspection Type settings."))
    #
    #     # Prepare the context for the report
    #     visit = self.env['inspection.visit'].browse(1)
    #     context = {
    #         'active_model': 'inspection.visit',
    #         'active_id': self.id,
    #         'active_ids': [self.id],
    #         'template_id': template_id.id,
    #         'lang': self.env.user.lang or 'en_US',
    #         'object': visit,  # Explicitly pass the inspection.visit record
    #         'safe': True,  # Ensure safe evaluation mode
    #     }
    #     print("Debug: Report Context:", {k: v if k != 'object' else v.id for k, v in context.items()})
    #
    #     # Call the report with the correct context
    #     report = self.env.ref('control_inspection_management.visit_details_report')
    #     print("Debug: Report Action:", report.name, report.report_name)
    #     return report.with_context(**context).report_action(self)

    # In your inspection.visit model
    def action_print_report(self):
        self.ensure_one()

        template_id = False
        if self.inspection_type_id:
            # Find the first inspection type that has a valid output template
            inspection_type_with_template = self.inspection_type_id.filtered(lambda t: t.output_template)
            if inspection_type_with_template:
                template_id = inspection_type_with_template[0].output_template
            else:
                # Fallback to the default template if no specific template is found
                template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
                                           raise_if_not_found=False)
        else:
            # If no inspection type is linked, use the default template
            template_id = self.env.ref('control_inspection_management.predefined_inspection_visit_report_template1',
                                       raise_if_not_found=False)

        if not template_id:
            raise UserError(_("No report template found. Please select a template in the Inspection Type settings."))

        return self.env.ref('control_inspection_management.visit_details_report').report_action(
            self,
            data={'template_id': template_id.id},
        )

    @api.constrains('name')
    def _check_unique_name(self):
        for record in self:
            existing_record = self.search([('name', '=', record.name), ('id', '!=', record.id)], limit=1)
            if existing_record:
                raise ValidationError(_("The same visit name already exists. Please use a unique name."))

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
