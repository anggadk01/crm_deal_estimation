from odoo import fields, models

class CrmStageInherit(models.Model):
    _inherit = 'crm.stage'

    is_review_stage = fields.Boolean(string='Mark as Reviewed on Entry', help="Last Reviewed Date is filled automatically.")
