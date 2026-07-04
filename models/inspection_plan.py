from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError
from datetime import datetime
from urllib.parse import quote_plus



class InspectionPlan(models.Model):
    _name = 'inspection.plan'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Inspection Plan'
    _mail_post_access = 'read'


    name = fields.Char(string='Plan Name',translate=True)
    description = fields.Text(string='Description')
    start_date = fields.Datetime(string='Start Date')
    end_date = fields.Datetime(string='End Date')
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'inspection_plan_attachment_rel',
        'plan_id',
        'attachment_id',
        string='Attachments',
        help="Attachments related to this inspection plan"
    )
    status = fields.Selection([
        ('new', 'New'),
        ('in_progress', 'In progress'),
        ('completed', 'Completed'),
        ('submitted', 'Submitted'),
    ], string='Visit Status', default='new')

    visit_type = fields.Selection([
        ('adhoc', 'Adhoc'),
        ('scheduled', 'Scheduled')]
        , string="Visit Type", required=True, default='adhoc')

    planned_visits_ids = fields.One2many(
        'inspection.visit',
        'plan_id',
        string='Planned Visits',
        domain=[('created_by_recurrence_rule', '=', False)]
    )

    visits_count = fields.Integer(
        compute='_compute_visits_count',
        string='Visits Count'
    )

    location = fields.Char(
        string="Location"
    )

    inspection_type_id = fields.Many2one(
        'inspection.type',
        string="Inspection Type"
    )
    recurring_visits_ids = fields.One2many(
        'inspection.visit',
        'plan_id',
        string='Recurring Visits',
        domain=[('created_by_recurrence_rule', '=', True)]
    )
    recurring_visits_count = fields.Integer(
        string='Recurring Visits Count',
        compute='_compute_recurring_visits_count'
    )

    @api.depends('recurring_visits_ids')
    def _compute_recurring_visits_count(self):
        for plan in self:
            plan.recurring_visits_count = len(plan.recurring_visits_ids)

    def action_view_recurring_visits(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': 'Recurring Visits',
            'res_model': 'inspection.visit',
            'view_mode': 'list,form',
            'domain': [('plan_id', '=', self.id), ('created_by_recurrence_rule', '=', True)],
            'context': {'default_plan_id': self.id, 'default_visit_type': 'scheduled','create': False,'delete': False},
        }

    @api.model_create_multi
    def create(self, vals_list):
        recs = super(InspectionPlan, self).create(vals_list)
        for rec in recs:
            if rec.attachment_ids:
                rec.attachment_ids.write({
                    'res_model': self._name,
                    'res_id': rec.id,
                })
        return recs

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



    @api.constrains('name')
    def _check_unique_name(self):
        for record in self:
            existing_record = self.search([('name', '=', record.name), ('id', '!=', record.id)], limit=1)
            if existing_record:
                raise ValidationError(_("The plan name must be unique."))



    @api.constrains('description')
    def _check_description_length(self):
        for record in self:
            if len(record.description) > 500:
                raise ValidationError(_("The description field cannot exceed 500 characters."))


    @api.constrains('start_date')
    def _check_start_date_today(self):
        for record in self:
            if record.start_date and record.start_date < datetime.combine(fields.Date.today(), datetime.min.time()):
                raise ValidationError(_("Start Date must be greater than or equal to today's date."))

    @api.constrains('start_date', 'end_date')
    def _check_date_order(self):
        for record in self:
            if record.start_date and record.end_date and record.start_date > record.end_date:
                raise ValidationError(_("End Date must be greater than or equal to Start Date."))


    def _compute_visits_count(self):
        for plan in self:
            plan.visits_count = len(plan.planned_visits_ids)

    def action_view_visits(self):
        self.ensure_one()

        if self.env.user.lang == 'ar_001':
            action_name = "زيارات الخطة"
        else:
            action_name = "Plan Visits"

        return {
            'type': 'ir.actions.act_window',
            'name': action_name,
            'res_model': 'inspection.visit',
            'view_mode': 'list,form,calendar',
            'domain': [('plan_id', '=', self.id)],
            'context': {'default_plan_id': self.id,
                        'default_visit_type': 'scheduled'},
        }

