import csv
import io

from odoo import _, http
from odoo.http import content_disposition, request
from odoo.addons.portal.controllers.portal import (
    CustomerPortal, pager as portal_pager)


class CrmEstimationPortal(CustomerPortal):

    def _get_estimation_domain(self):
        commercial_partner = request.env.user.partner_id.commercial_partner_id
        return [('type', '=', 'opportunity'),
                ('partner_id', 'child_of', commercial_partner.id)]

    def _get_estimation_lead(self, lead_id):        
        lead = request.env['crm.lead'].search(
            [('id', '=', lead_id)] + self._get_estimation_domain(), limit=1)
        return lead.sudo() if lead else None

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        if 'estimation_count' in counters:
            lead_model = request.env['crm.lead']
            values['estimation_count'] = (
                lead_model.search_count(self._get_estimation_domain())
                if lead_model.has_access('read') else 0)
        return values

    @http.route(['/my/estimations', '/my/estimations/page/<int:page>'],
                type='http', auth='user', website=True)
    def portal_my_estimations(self, page=1, sortby=None, **kw):
        lead_model = request.env['crm.lead']
        sortings = {
            'date': {'label': _("Newest"), 'order': 'create_date desc'},
            'amount': {'label': _("Amount"),
                       'order': 'total_estimation_amount desc'},
            'name': {'label': _("Name"), 'order': 'name'},}
        
        sortby = sortby if sortby in sortings else 'date'
        domain = self._get_estimation_domain()
        total = lead_model.search_count(domain)
        pager = portal_pager(
            url='/my/estimations', url_args={'sortby': sortby},
            total=total, page=page, step=self._items_per_page)
        leads = lead_model.search(
            domain, order=sortings[sortby]['order'],
            limit=self._items_per_page, offset=pager['offset'])
        values = self._prepare_portal_layout_values()
        values.update({
            'leads': leads.sudo(),
            'page_name': 'estimations',
            'default_url': '/my/estimations',
            'pager': pager,
            'searchbar_sortings': sortings,
            'sortby': sortby,})
        return request.render('crm_estimation.portal_my_estimations', values)

    @http.route('/my/estimations/<int:lead_id>', type='http',
                auth='user', website=True)
    def portal_my_estimation_detail(self, lead_id, **kw):
        lead = self._get_estimation_lead(lead_id)
        if not lead:
            return request.redirect('/my')
        values = self._prepare_portal_layout_values()
        values.update({'lead': lead, 'page_name': 'estimations'})
        return request.render('crm_estimation.portal_my_estimation_page', values)

    @http.route('/my/estimations/<int:lead_id>/download', type='http',
                auth='user', website=True)
    def portal_my_estimation_download(self, lead_id, **kw):
        lead = self._get_estimation_lead(lead_id)
        if not lead:
            return request.redirect('/my')
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(['Description', 'Category', 'Quantity',
                         'Unit Price', 'Discount (%)', 'Subtotal'])
        for line in lead.estimation_line_ids:
            writer.writerow([line.name, line.category, line.quantity,
                             line.unit_price, line.discount, line.subtotal])
        writer.writerow(['', '', '', '', 'Total', lead.total_estimation_amount])
        filename = 'estimation_%s.csv' % ((lead.estimation_code or 'new').replace('/', '_'))
        return request.make_response(buffer.getvalue(), headers=[
            ('Content-Type', 'text/csv; charset=utf-8'),
            ('Content-Disposition', content_disposition(filename)),])
