from odoo import fields, models, api

class Inspectors(models.Model):
    _name = 'inspection.inspector'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _description = 'Inspectors'

    name = fields.Many2one(
        'res.partner',
        string="Inspector Name",
        required=True
    )
    department_id = fields.Many2one(
        'hr.department',
        string="Inspector Department",
        compute='_compute_department_id',
        store=True,
        readonly=True
    )
    is_active = fields.Boolean(string="Is Active", default=True)

    @api.depends('name')
    def _compute_department_id(self):
        for inspector in self:
            employee = inspector.name.employee_ids
            if employee:
                inspector.department_id = employee.department_id
            else:
                inspector.department_id = False


    @api.onchange('name')
    def _onchange_name(self):
        self._compute_department_id()
