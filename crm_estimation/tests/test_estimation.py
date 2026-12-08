from datetime import timedelta
from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged
from .common import EstimationCommon

@tagged('post_install', '-at_install')
class TestEstimation(EstimationCommon):

    def test_subtotal_and_total_multi_record(self):
        lead_a = self._make_lead('A', lines=[(2, 1000, 10), (1, 500, 0)])
        lead_b = self._make_lead('B', lines=[(4, 250, 50)])
        self.assertEqual(lead_a.estimation_line_ids[0].subtotal, 1800.0)
        self.assertEqual(lead_a.total_estimation_amount, 2300.0)
        self.assertEqual(lead_b.total_estimation_amount, 500.0)
        (lead_a | lead_b).estimation_line_ids.write({'discount': 0.0})
        self.assertEqual(lead_a.total_estimation_amount, 2500.0)
        self.assertEqual(lead_b.total_estimation_amount, 1000.0)

    def test_high_value_flag(self):
        low = self._make_lead('Low', lines=[(1, 49999999, 0)])
        high = self._make_lead('High', lines=[(1, 50000000, 0)])
        self.assertFalse(low.is_high_value_deal)
        self.assertTrue(high.is_high_value_deal)
        high.estimation_line_ids.discount = 10
        self.assertFalse(high.is_high_value_deal)

    def test_onchange_category_and_discount_warning(self):
        line = self.env['crm.lead.estimation.line'].new(
            {'category': 'hardware', 'discount': 20.0})
        line._onchange_category()
        self.assertEqual(line.unit_price, 5000000.0)
        self.assertEqual(line.discount, 0.0)
        line.discount = 35.0
        self.assertIn('warning', line._onchange_discount())
        line.discount = 10.0
        self.assertFalse(line._onchange_discount())

    def test_sequence_only_when_lines_present(self):
        without = self._make_lead('No lines')
        with_lines = self._make_lead('Lines', lines=[(1, 100, 0)])
        self.assertEqual(without.estimation_code, 'New')
        self.assertRegex(with_lines.estimation_code, r'^EST/\d{4}/\d{4}$')
        other = self._make_lead('Lines 2', lines=[(1, 100, 0)])
        self.assertNotEqual(with_lines.estimation_code, other.estimation_code)

    def test_write_syncs_expected_revenue(self):
        lead = self._make_lead('Sync', lines=[(1, 1000, 0)])
        self.assertEqual(lead.expected_revenue, 1000.0)
        lead.write({'estimation_line_ids': [(0, 0, {
            'name': 'More', 'quantity': 2, 'unit_price': 500, 'discount': 0})]})
        self.assertEqual(lead.expected_revenue, 2000.0)
        lead.estimation_line_ids[0].unit_price = 3000
        self.assertEqual(lead.expected_revenue, 4000.0)

    def test_set_won_validation(self):
        lead = self._make_lead('Big', lines=[(1, 60000000, 0)])
        self.assertTrue(lead.is_high_value_deal)
        with self.assertRaises(UserError):
            lead.action_set_won()
        lead.action_mark_reviewed()
        lead.action_set_won()
        self.assertEqual(lead.probability, 100)

    def test_set_won_normal_deal_not_blocked(self):
        lead = self._make_lead('Small', lines=[(1, 1000, 0)])
        lead.action_set_won()
        self.assertEqual(lead.probability, 100)

    def test_review_stage_sets_last_reviewed_date(self):
        stage = self.env['crm.stage'].create(
            {'name': 'Review me', 'is_review_stage': True})
        lead = self._make_lead('Stage', lines=[(1, 100, 0)])
        self.assertFalse(lead.last_reviewed_date)
        lead.stage_id = stage
        self.assertTrue(lead.last_reviewed_date)

    def test_pipeline_summary(self):
        big = self._make_lead('Big', lines=[(1, 90000000, 0)])
        mid = self._make_lead('Mid', lines=[(1, 60000000, 0)])
        self._make_lead('Small', lines=[(1, 1000, 0)])
        summary = self.env['crm.lead'].with_user(
            self.salesman).get_high_priority_pipeline_summary(limit=1)
        self.assertEqual(summary['total_count'], 2)
        self.assertEqual(summary['total_amount'], 150000000.0)
        self.assertEqual(len(summary['records']), 1)
        self.assertEqual(summary['records'][0]['id'], big.id)
        self.assertEqual(summary['records'][0]['partner_id']['id'], self.partner.id)
        self.assertNotIn('description', summary['records'][0])
        self.assertTrue(mid)

    def _make_stale(self, lead, days=10):
        old = fields.Datetime.now() - timedelta(days=days)
        self.env.cr.execute(
            "UPDATE crm_lead SET write_date = %s, last_reviewed_date = %s "
            "WHERE id = %s", (old, old, lead.id))
        lead.invalidate_recordset()

    def test_cron_flags_stale_without_duplicates(self):
        stale = self._make_lead('Stale', lines=[(1, 60000000, 0)])
        fresh = self._make_lead('Fresh', lines=[(1, 60000000, 0)])
        small = self._make_lead('Small', lines=[(1, 1000, 0)])
        for lead in (stale, small):
            self._make_stale(lead)
        activities = lambda lead: self.env['mail.activity'].search([('res_model', '=', 'crm.lead'), ('res_id', '=', lead.id)])
        self.env['crm.lead']._cron_flag_stale_high_value_deals()
        self.assertEqual(len(activities(stale)), 1)
        self.assertEqual(activities(stale).user_id, self.salesman)
        self.assertEqual(activities(stale).date_deadline, fields.Date.context_today(stale))
        self.assertFalse(activities(fresh))
        self.assertFalse(activities(small))
        self.env['crm.lead']._cron_flag_stale_high_value_deals()
        self.assertEqual(len(activities(stale)), 1)
