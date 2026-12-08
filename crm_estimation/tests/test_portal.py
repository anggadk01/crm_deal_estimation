from odoo.tests import HttpCase, tagged
from .common import EstimationCommon

@tagged('post_install', '-at_install')
class TestEstimationPortal(EstimationCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.portal_user = cls._create_user('est_portal', ['base.group_portal'])
        cls.other_partner = cls.env['res.partner'].create({'name': 'Other Co'})
        cls.own_lead = cls._make_lead(
            'Own Deal', lines=[(1, 1000, 0)],
            partner_id=cls.portal_user.partner_id.id)
        cls.foreign_lead = cls._make_lead(
            'Foreign Deal', lines=[(1, 1000, 0)],
            partner_id=cls.other_partner.id)

    def test_orm_isolation(self):
        leads = self.env['crm.lead'].with_user(self.portal_user).search([])
        self.assertIn(self.own_lead, leads)
        self.assertNotIn(self.foreign_lead, leads)
        lines = self.env['crm.lead.estimation.line'].with_user(
            self.portal_user).search([])
        self.assertEqual(lines.lead_id, self.own_lead)

    def test_portal_pages(self):
        self.authenticate('est_portal', 'est_portal')
        res = self.url_open('/my/estimations')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Own Deal', res.text)
        self.assertNotIn('Foreign Deal', res.text)
        res = self.url_open('/my/estimations/%s' % self.own_lead.id)
        self.assertIn(self.own_lead.estimation_code, res.text)
        res = self.url_open('/my/estimations/%s/download' % self.own_lead.id)
        self.assertEqual(res.headers['Content-Type'].split(';')[0], 'text/csv')
        # Foreign opportunity: redirected away, content never exposed
        res = self.url_open('/my/estimations/%s' % self.foreign_lead.id)
        self.assertNotIn('Foreign Deal', res.text)
        res = self.url_open('/my/estimations/%s/download' % self.foreign_lead.id)
        self.assertNotEqual(res.headers['Content-Type'].split(';')[0], 'text/csv')
