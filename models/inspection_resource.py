from odoo import models, fields, api,_
from odoo.exceptions import ValidationError, UserError

class InspectionResource(models.Model):
    _name = "inspection.resource"
    _description = "Inspection Resource"

    asset_serial = fields.Char(
        string="Asset Serial",
        copy=False,
        readonly=True,
        default=lambda x: _('New'),
        tracking=1
    )
    name = fields.Char(
        string="Resource Name",
        required=True,
        size=250
    )
    category_id = fields.Many2one(
        'inspection.resource.category',
        string="Category",
        required=True
    )
    sub_category_id = fields.Many2one(
        'inspection.resource.category',
        string="Sub Category",
        domain="[('parent_id', '=', category_id)]",
        required=True
    )
    status = fields.Selection(
        [
            ('available', 'Available'),
            ('in_use', 'In Use'),
            ('maintenance', 'Under Maintenance'),
            ('damaged', 'Damaged'),
        ],
        string="Status",
        required=True,
        default='available'
    )

    is_manager_editable = fields.Boolean(
        compute='_compute_is_manager_editable',
        string='Editable by Manager'
    )
    linked_inspection_types = fields.Many2many(
        'inspection.type',
        string='Linked Inspection Types',
        compute='_compute_linked_inspection_types',
        store=False
    )

    @api.constrains('name')
    def _check_name_uniqueness(self):
        for record in self:
            if self.env['inspection.resource'].search_count([('name', '=', record.name), ('id', '!=', record.id)]) > 0:
                raise ValidationError(_("The resource name '%s' must be unique.") % record.name)

    def _compute_linked_inspection_types(self):
        for record in self:
            inspection_types = self.env['inspection.type'].search([
                ('resource_ids', 'in', record.id)
            ])
            print("inspection_types",inspection_types)
            record.linked_inspection_types = inspection_types

    @api.depends('linked_inspection_types')
    def _compute_is_manager_editable(self):
        is_manager = self.env.user.has_group('control_inspection_management.group_inspection_manager')
        for record in self:
            record.is_manager_editable = is_manager and not record.linked_inspection_types

    def write(self, vals):
        """Override write to restrict editing if linked to an inspection type."""
        for record in self:
            if record.linked_inspection_types:
                linked_names = ', '.join(record.linked_inspection_types.mapped('inspection_type_name'))
                raise UserError(
                    _("You cannot edit this resource because it is linked to the following inspection types: %s") % linked_names
                )
        return super(InspectionResource, self).write(vals)

    def unlink(self):
        """Override unlink to restrict deletion if linked to an inspection type."""
        for record in self:
            if record.linked_inspection_types:
                linked_names = ', '.join(record.linked_inspection_types.mapped('inspection_type_name'))
                raise UserError(
                    _("You cannot delete this resource because it is linked to the following inspection types: %s") % linked_names
                )
        return super(InspectionResource, self).unlink()

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('asset_serial') or vals['asset_serial'] == _('New'):
                vals['asset_serial'] = self.env['ir.sequence'].next_by_code('inspection.resource') or _('New')
        res = super(InspectionResource, self).create(vals_list)
        return res

    @api.constrains('name')
    def _check_name_length(self):
        for rec in self:
            if len(rec.name) > 250:
                raise ValidationError(_("Category Name must not exceed 250 characters."))