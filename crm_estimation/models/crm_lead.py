from datetime import timedelta
from odoo import _, api, fields, models
from odoo.exceptions import UserError

# parameter
HIGH_VALUE_THRESHOLD = 50000000.0
STALE_DAYS = 7
STALE_ACTIVITY_SUMMARY = 'Stale high-value deal: follow up'
SUMMARY_FIELDS = ['name', 'estimation_code', 'partner_id', 'stage_id', 'total_estimation_amount', 'last_reviewed_date']


class CrmLeadInherit(models.Model):
    _inherit = 'crm.lead'

    estimation_code = fields.Char(string='Estimation Reference', readonly=True, copy=False, default='New')
    estimation_line_ids = fields.One2many('crm.lead.estimation.line', 'lead_id', string='Estimation Lines', copy=False)
    total_estimation_amount = fields.Monetary(compute='_compute_total_estimation_amount', store=True, currency_field='company_currency')
    is_high_value_deal = fields.Boolean(compute='_compute_is_high_value_deal', store=True)
    last_reviewed_date = fields.Datetime(copy=False, readonly=True)

    
    @api.depends('estimation_line_ids.subtotal')
    def _compute_total_estimation_amount(self):
        for lead in self:
            lead.total_estimation_amount = sum(lead.estimation_line_ids.mapped('subtotal'))

    @api.depends('total_estimation_amount')
    def _compute_is_high_value_deal(self):
        for lead in self:
            lead.is_high_value_deal = (lead.total_estimation_amount >= HIGH_VALUE_THRESHOLD)

    @api.model_create_multi
    def create(self, vals_list):
        vals_list = [dict(vals) for vals in vals_list]
        sequence = self.env['ir.sequence']
        for vals in vals_list:
            if (vals.get('estimation_line_ids')
                    and vals.get('estimation_code', 'New') == 'New'):
                vals['estimation_code'] = (sequence.next_by_code('crm.lead.estimation') or 'New')
        leads = super().create(vals_list)
        leads._sync_expected_revenue()
        return leads

    def write(self, vals):
        vals = dict(vals)
        if vals.get('stage_id'):
            stage = self.env['crm.stage'].browse(vals['stage_id'])
            if stage.is_won:
                self._check_won_requirements()
            if stage.is_review_stage and 'last_reviewed_date' not in vals:
                vals['last_reviewed_date'] = fields.Datetime.now()
        res = super().write(vals)
        if 'estimation_line_ids' in vals:
            self._sync_expected_revenue()
        return res

    def action_set_won(self):        
        self._check_won_requirements()
        return super().action_set_won()

    def _check_won_requirements(self):
        for lead in self:
            if not lead.is_high_value_deal:
                continue
            if not lead.estimation_line_ids:
                raise UserError(_(
                    "High-value opportunity '%s' needs at least one "
                    "estimation line before it can be marked as Won.",
                    lead.name))
            if not lead.last_reviewed_date:
                raise UserError(_(
                    "High-value opportunity '%s' must be reviewed "
                    "(Last Reviewed Date) before it can be marked as Won.",
                    lead.name))

    def _sync_expected_revenue(self):
        for lead in self:
            if (lead.estimation_line_ids
                    and lead.expected_revenue != lead.total_estimation_amount):
                lead.expected_revenue = lead.total_estimation_amount

    def action_mark_reviewed(self):
        self.write({'last_reviewed_date': fields.Datetime.now()})
        for lead in self:
            lead.message_post(body=_("Estimation reviewed."))
        return True

    #3 search
    def _get_pipeline_owner_domain(self):
        user = self.env.user
        if user.has_group('sales_team.group_sale_manager'):
            teams = self.env['crm.team'].search(
                ['|', ('user_id', '=', user.id), ('member_ids', 'in', user.id)])
            return ['|', ('user_id', '=', user.id), ('team_id', 'in', teams.ids)]
        return [('user_id', '=', user.id)]

    @api.model
    def get_high_priority_pipeline_summary(self, limit=20):        
        limit = max(1, min(int(limit or 20), 200))
        base_domain = [
            ('probability', '>', 0),
            ('active', '=', True),
        ] + self._get_pipeline_owner_domain()
        high_domain = base_domain + [('is_high_value_deal', '=', True)]

        total_count = self.search_count(high_domain)        
        grouped = self._read_group(
            base_domain + [('total_estimation_amount', '>', 0)],
            groupby=['is_high_value_deal'],
            aggregates=['__count', 'total_estimation_amount:sum'])
        overall_count = sum(row[1] for row in grouped)
        overall_amount = sum(row[2] for row in grouped)
        high_amount = sum(row[2] for row in grouped if row[0])

        rows = self.search_read(
            high_domain, fields=SUMMARY_FIELDS,
            order='total_estimation_amount desc', limit=limit)
        return {
            'total_count': total_count,
            'total_amount': high_amount,
            'overall_count': overall_count,
            'overall_amount': overall_amount,
            'records': [self._prepare_summary_record(row) for row in rows]}

    @api.model
    def _prepare_summary_record(self, row):
        """Turn many2one tuples into dictionaries ready for the front-end."""
        for key in ('partner_id', 'stage_id'):
            value = row.get(key)
            row[key] = {'id': value[0], 'name': value[1]} if value else False
        return row

    #cron jika gak updt
    @api.model
    def _get_stale_high_value_domain(self, limit_date):
        return [
            ('active', '=', True),
            ('type', '=', 'opportunity'),
            ('is_high_value_deal', '=', True),
            ('probability', '>', 0),
            ('stage_id.is_won', '=', False),
            ('user_id', '!=', False),
            ('write_date', '<', limit_date),
            '|', ('last_reviewed_date', '=', False),
                 ('last_reviewed_date', '<', limit_date)]

    @api.model
    def _cron_flag_stale_high_value_deals(self, stale_days=STALE_DAYS):
        limit_date = fields.Datetime.now() - timedelta(days=stale_days)
        leads = self.search(self._get_stale_high_value_domain(limit_date))
        if not leads:
            return True
        activity_type = self.env.ref('mail.mail_activity_data_todo')
        already_flagged = set(
            self.env['mail.activity'].search_fetch(
                [('res_model', '=', 'crm.lead'),
                 ('res_id', 'in', leads.ids),
                 ('activity_type_id', '=', activity_type.id),
                 ('summary', '=', STALE_ACTIVITY_SUMMARY)],
                ['res_id']).mapped('res_id'))
        today = fields.Date.context_today(self)
        for lead in leads.filtered(lambda rec: rec.id not in already_flagged):
            lead.activity_schedule(
                'mail.mail_activity_data_todo',
                date_deadline=today,
                summary=STALE_ACTIVITY_SUMMARY,
                note=_("This high-value deal has had no update or review "
                       "for more than %s days.", stale_days),
                user_id=lead.user_id.id)
        return True
