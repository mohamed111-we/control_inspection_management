from odoo import fields, models,api,_

from odoo.exceptions import ValidationError

class Violations(models.Model):
    _name = 'inspection.violations'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    _description = 'Violations'

    _sql_constraints = [
        ('name_unique', 'UNIQUE(name)',
         'The same violation name already exists. Please use a unique name.')
    ]

    name = fields.Char(
        string="Violation Name",
        required=True,size=250
    )

    visit_id = fields.Many2one('inspection.visit', string='Inspection Visit')
    date = fields.Date(string="Date")
    checked_item_id = fields.Many2one('inspection.item', string="Checked Item")

    description = fields.Text(
        string="Description"
    )

    related_penalties = fields.Many2many(
        'inspection.penalties',
        string="Related Penalties"
    )

    corrective_action_description = fields.Text(
        string="Corrective action description"
    )
    amount = fields.Float(
        string="Amount"
    )

    violations_status = fields.Selection([
        ('open', 'Open'),
        ('resolved', 'Resolved'),
    ], string="Violation Status")

    @api.constrains('name')
    def _check_length_name(self):
        for rec in self:
            if len(rec.name) > 250:
                    raise ValidationError(
                        _("The Violation Name field cannot exceed 250 characters. Please shorten the Violation Name.")
                    )

    @api.constrains('description')
    def _check_length_description(self):
        for rec in self:
            if len(rec.description) > 500:
                raise ValidationError(
                    _("Violation Description must not exceed 500 characters.")
                )

    @api.constrains('corrective_action_description')
    def _check_length_corrective_action_description(self):
        for rec in self:
            if rec.corrective_action_description and len(rec.corrective_action_description) > 1000:
                raise ValidationError(

                    _("Corrective action description must not exceed 1000 characters.")

                )
