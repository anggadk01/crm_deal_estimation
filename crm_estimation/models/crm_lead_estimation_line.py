from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

CATEGORY_DEFAULT_PRICE = {'service': 1000000.0,
                        'hardware': 5000000.0,
                        'license': 2500000.0}
DISCOUNT_WARNING_THRESHOLD = 30.0
SYNC_FIELDS = {'quantity', 'unit_price', 'discount', 'lead_id'}

class CrmLeadEstimationLine(models.Model):
    _name = 'crm.lead.estimation.line'
    _description = 'CRM Lead Estimation Line'
    _order = 'sequence, id'

    name = fields.Char(string='Description', required=True)
    sequence = fields.Integer(default=10)
    lead_id = fields.Many2one('crm.lead', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='lead_id.company_id', store=True, index=True)
    currency_id = fields.Many2one('res.currency', string='Currency', related='lead_id.company_currency', readonly=True)
    category = fields.Selection(
        [('service', 'Service'),
         ('hardware', 'Hardware'),
         ('license', 'License')], required=True, default='service')
    quantity = fields.Float(default=1.0)
    unit_price = fields.Monetary(currency_field='currency_id')
    discount = fields.Float(string='Discount (%)', default=0.0)
    subtotal = fields.Monetary(compute='_compute_subtotal', store=True, currency_field='currency_id')

    
    @api.depends('quantity', 'unit_price', 'discount')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = (line.quantity * line.unit_price * (1.0 - line.discount / 100.0))

    @api.constrains('discount', 'quantity')
    def _check_values(self):
        for line in self:
            if not 0.0 <= line.discount <= 100.0:
                raise ValidationError(_("Discount must be between 0 and 100."))
            if line.quantity < 0.0:
                raise ValidationError(_("Quantity cannot be negative."))

    @api.onchange('category')
    def _onchange_category(self):
        for line in self:
            line.unit_price = CATEGORY_DEFAULT_PRICE.get(line.category, 0.0)
            line.discount = 0.0

    @api.onchange('discount')
    def _onchange_discount(self):
        if self.discount > DISCOUNT_WARNING_THRESHOLD:
            return {
                'warning': {
                    'title': _("High discount"),
                    'message': _(
                        "A discount above %(limit)s%% needs managerial approval.",
                        limit=int(DISCOUNT_WARNING_THRESHOLD)),},}

    @api.model_create_multi
    def create(self, vals_list):
        lines = super().create(vals_list)
        lines.lead_id._sync_expected_revenue()
        return lines

    def write(self, vals):
        res = super().write(vals)
        if SYNC_FIELDS & set(vals):
            self.lead_id._sync_expected_revenue()
        return res

    def unlink(self):
        leads = self.lead_id
        res = super().unlink()
        leads.exists()._sync_expected_revenue()
        return res
