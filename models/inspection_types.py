from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError
from lxml import etree


class InspectionType(models.Model):
    _name = 'inspection.type'
    _description = 'Inspection Type'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _rec_name = 'inspection_type_name'

    inspection_type_name = fields.Char(
        string='Inspection Type Name',
        required=True,
        size=250
    )

    description = fields.Text(
        string='Description',
        required=True
    )

    apply_scoring = fields.Boolean(
        string="Apply Scoring"
    )

    inspection_items = fields.One2many(
        'inspection.item',
        'inspection_type_id',
        string="Inspection Items",
        required=True
    )

    required_minimum_score = fields.Float(
        string="Required Minimum Score (%)",
        help="Minimum score percentage required (0-100)",
        digits=(3, 2)
    )

    history_ids = fields.One2many(
        'inspection.history',
        'inspection_type_id',
        string="History"
    )

    output_template = fields.Many2one(
        'mail.template',
        string="Output template",
        domain="[('model_id', '=', 'inspection.visit')]"
    )

    active = fields.Boolean(
        string="Is active"
    )

    item_ids = fields.One2many(
        'inspection.item',
        'inspection_type_id',
        string="Inspection Items",
        required=True
    )
    total_score = fields.Float(
        string="Total Scores",
        compute='_compute_total_score',
        store=True,
        digits=(3, 2)
    )

    total_items = fields.Integer(
        string="Total number of Items",
        compute='_compute_total_items',
        store=True
    )

    resource_ids = fields.Many2many(
        'inspection.resource',
        'inspection_type_resource_rel',
        'inspection_type_id',
        'resource_id',
        string='Inspection Resource',
    )

    status = fields.Selection([
        ('new', 'New'),
        ('in_progress', 'In progress'),
        ('completed', 'Completed'),
        ('submitted', 'Submitted'),
    ], string='Status', default='new')

    @api.depends('inspection_items.display_type')
    def _compute_total_items(self):
        for record in self:
            record.total_items = len(record.inspection_items.filtered(lambda x: x.display_type == 'line_item'))

    @api.depends('inspection_items.score')
    def _compute_total_score(self):
        for record in self:
            record.total_score = sum(record.inspection_items.mapped('score'))

    @api.constrains('inspection_type_name')
    def _check_unique_inspection_type_name(self):
        for record in self:
            existing_record = self.search([
                ('inspection_type_name', 'ilike', record.inspection_type_name),
                ('id', '!=', record.id)
            ], limit=1)
            if existing_record:
                raise ValidationError(_("The same type name already exists. Please use a unique name."))

    @api.constrains('inspection_items')
    def _check_inspection_items(self):
        for record in self:
            if not record.inspection_items:
                raise ValidationError(_("Inspection Items are required and cannot be empty."))

    @api.constrains('required_minimum_score')
    def _check_required_minimum_score(self):
        for rec in self:
            if rec.apply_scoring and (rec.required_minimum_score < 0 or rec.required_minimum_score > 100):
                raise ValidationError(
                    _("Required Minimum Score must be between 0% and 100%")
                )

    @api.constrains('inspection_type_name')
    def _check_length_inspection_type_name(self):
        for rec in self:
            if len(rec.inspection_type_name) > 250:
                raise ValidationError(
                    _("Inspection Type Name must not exceed 250 characters.")
                )

    @api.constrains('description')
    def _check_length_description(self):
        for rec in self:
            if len(rec.description) > 500:
                raise ValidationError(
                    _("Description must not exceed 500 characters.")
                )

    @api.model
    def create(self, vals):
        if not vals.get('output_template'):
            predefined_template = self.env.ref(
                'control_inspection_management.predefined_inspection_visit_report_template1')
            if predefined_template:
                vals['output_template'] = predefined_template.id
        return super(InspectionType, self).create(vals)


class InspectionItem(models.Model):
    _name = 'inspection.item'
    _description = 'Inspection Item'
    _order = 'sequence'

    name = fields.Char(string="Item Name", required=True)
    type = fields.Selection([
        ('item', 'Item'),
        ('section', 'Section')
    ], string="Item Type", compute="_compute_type", store=True)

    is_mandatory = fields.Boolean(string="Is Mandatory")
    sequence = fields.Integer(string="Sequence", default=1)
    inspection_type_id = fields.Many2one('inspection.type', string="Inspection Type")
    score = fields.Float(string="Score (%)", digits=(3, 2))
    display_type = fields.Selection(
        selection=[
            ('line_item', "Item"),
            ('line_section', "Section"),
        ],
        default=False
    )
    how_to_check = fields.Text(
        string="How to check"
    )

    @api.constrains('how_to_check')
    def _check_length_how_to_check(self):
        for rec in self:
            if rec.how_to_check and len(rec.how_to_check) > 500:
                raise ValidationError(
                    _("How to check must not exceed 500 characters.")
                )

    @api.constrains('score')
    def _check_score(self):
        for rec in self:
            if rec.score and (rec.score < 0 or rec.score > 100):
                raise ValidationError(
                    _("Score must be between 0% and 100%")
                )

    @api.depends("display_type")
    def _compute_type(self):
        for rec in self:
            if rec.display_type == "line_item":
                rec.type = "item"
            else:
                rec.type = "section"

    def create_inspection_history(self, change_description=None):
        item_type = _("Item") if self.display_type == "line_item" else _("Section")
        self.env['inspection.history'].create({
            'user_id': self.env.user.id,
            'change_date': fields.Datetime.now(),
            'inspection_type_id': self.inspection_type_id.id,
            'change_description': _(
                "The %(item_type)s: %(name)s %(change_description)s",
                item_type=item_type,
                name=self.name,
                change_description=change_description or ""
            )
        })

    @api.model
    def create(self, vals):
        if vals.get('display_type') and 'is_mandatory' not in vals:
            vals['is_mandatory'] = False

        record = super().create(vals)

        if record.display_type == "line_item":
            record.create_inspection_history(_("A new item has been added"))
        else:
            record.create_inspection_history(_("A new section has been added"))

        return record

    def unlink(self):
        for rec in self:
            rec.create_inspection_history(_("has been deleted"))
        return super(InspectionItem, self).unlink()

    def write(self, values):
        if 'display_type' in values and self.filtered(
                lambda line: line.display_type != values.get('display_type')
        ):
            raise UserError(
                _("You cannot change the type of an inspection item.")
            )

        for rec in self:
            changes = []
            for field_name, new_val in values.items():
                if field_name in rec._fields and field_name not in ('inspection_type_id', 'display_type'):
                    old_val = rec[field_name]
                    if old_val != new_val:
                        if field_name == 'name':
                            changes.append(_("has been changed from %(old)s to %(new)s", old=old_val, new=new_val))
                        else:
                            field_desc = rec._fields[field_name].string
                            changes.append(_("%(field)s changed from %(old)s to %(new)s", field=field_desc, old=old_val,
                                             new=new_val))

            if changes:
                if len(changes) == 1 and changes[0].startswith(_("has been changed")):
                    rec.create_inspection_history(changes[0])
                else:
                    rec.create_inspection_history(_("has been updated: ") + " ".join(changes))

        return super().write(values)

    @api.constrains('score', 'inspection_type_id')
    def _check_total_score(self):
        for rec in self:
            if rec.inspection_type_id and rec.inspection_type_id.apply_scoring:
                total_score = sum(rec.inspection_type_id.inspection_items.mapped('score'))
                if total_score > 100:
                    raise ValidationError(_("The total score for the inspection type cannot exceed 100%%."))


class InspectionHistory(models.Model):
    _name = 'inspection.history'
    _description = 'Inspection History'

    user_id = fields.Many2one('res.users', string="User", default=lambda self: self.env.user)
    change_date = fields.Datetime(string="Change Date", default=fields.Datetime.now)
    change_description = fields.Text(string="Change Description")
    inspection_type_id = fields.Many2one('inspection.type', string="Inspection Type")
