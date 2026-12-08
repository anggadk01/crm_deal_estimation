from odoo.tests.common import TransactionCase


class EstimationCommon(TransactionCase):

    @classmethod
    def _group_field(cls):
        users = cls.env['res.users']
        return 'group_ids' if 'group_ids' in users._fields else 'groups_id'

    @classmethod
    def _create_user(cls, login, xmlids):
        groups = [cls.env.ref(xmlid).id for xmlid in xmlids]
        return cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': login,
            'login': login,
            'email': '%s@example.com' % login,
            'password': login,
            cls._group_field(): [(6, 0, groups)],})

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.salesman = cls._create_user('est_sales', ['sales_team.group_sale_salesman'])
        cls.partner = cls.env['res.partner'].create({'name': 'Test Customer'})

    @classmethod
    def _make_lead(cls, name, lines=None, **kwargs):
        vals = {
            'name': name,
            'type': 'opportunity',
            'partner_id': cls.partner.id,
            'user_id': cls.salesman.id,}
        vals.update(kwargs)
        if lines:
            vals['estimation_line_ids'] = [
                (0, 0, {'name': 'Item', 'quantity': qty, 'unit_price': price,
                        'discount': disc})
                for qty, price, disc in lines]
        return cls.env['crm.lead'].create(vals)
