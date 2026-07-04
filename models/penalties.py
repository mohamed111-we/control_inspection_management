from odoo import fields, models, api, _
from odoo.exceptions import ValidationError


class Penalties(models.Model):
    _name = 'inspection.penalties'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Penalties'

    _sql_constraints = [
        ('name_unique', 'UNIQUE(name)',
         'The same penalty name already exists. Please use a unique name.')
    ]

    name = fields.Char(
        string="Penalty Name",
        required=True
    )

    description = fields.Text(
        string="Description"
    )

    type = fields.Selection(
        string="Type",
        selection=[('warning', 'Warning'), ('fine', 'Fine')],
        default='warning',
        help="Penalty type"
    )
    status = fields.Selection(selection=[
        ('issued', 'Issued'),
        ('paid', 'Paid'),
        ('waived', 'Waived')],
        string="Status",
        default='issued',
        help="Penalty status"
    )
    amount = fields.Float(
        string="Amount",
        help="Penalty amount"
    )

    @api.constrains('name')
    def _check_length_penalty_name(self):
        for rec in self:
            if len(rec.name) > 250:
                raise ValidationError(
                    _("The Penalty name field cannot exceed 250 characters. Please shorten the penalty name.")
                )

    @api.constrains('description')
    def _check_length_description(self):
        for rec in self:
            if rec.description:
                if len(rec.description) > 500:
                    raise ValidationError(
                        _("Penalty description must not exceed 500 characters."))
