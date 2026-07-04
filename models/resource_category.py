from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ResourceCategory(models.Model):
    _name = 'inspection.resource.category'
    _description = 'Inspection Resource Category'
    _parent_name = 'parent_id'
    _parent_store = True
    _rec_name = 'complete_name'
    _order = 'name'

    name = fields.Char(
        string='Category Name',
        required=True,
        size=250
    )
    parent_id = fields.Many2one(
        'inspection.resource.category',
        string='Parent Category',
        index=True
    )
    parent_path = fields.Char(
        string='Parent Path',
        index=True
    )
    child_ids = fields.One2many(
        'inspection.resource.category',
        'parent_id',
        string='Sub Categories'
    )
    complete_name = fields.Char(
        string='Complete Category Name',
        compute='_compute_complete_name',
        store=True
    )

    @api.depends('name', 'parent_id')
    def _compute_complete_name(self):
        for category in self:
            if category.parent_id:
                category.complete_name = '%s / %s' % (category.parent_id.complete_name, category.name)
            else:
                category.complete_name = category.name

    @api.constrains('name')
    def _check_name_uniqueness(self):
        for record in self:
            if self.env['inspection.resource.category'].search_count(
                    [('name', '=', record.name), ('id', '!=', record.id)]) > 0:
                raise ValidationError(_("The category name '%s' must be unique.") % record.name)

    @api.constrains('name')
    def _check_name_length(self):
        for rec in self:
            if len(rec.name) > 250:
                raise ValidationError(_("Category Name must not exceed 250 characters."))