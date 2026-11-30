import re

import requests

from odoo import http
from odoo.http import request


class CtiPortalController(http.Controller):

    @http.route(
        '/portal',
        type='http',
        auth='public',
        website=True,
        sitemap=True,
        list_as_website_content='Portal de consultas',
        readonly=True,
    )
    def public_landing(self, **kwargs):
        return request.render('cti_core.portal_landing', {
            'is_public': request.env.user._is_public(),
        })

    @http.route(
        '/my/consultas',
        type='http',
        auth='user',
        website=True,
        readonly=True,
        sitemap=False,
    )
    def portal_intelligence_catalog(self, **kwargs):
        categories = request.env['cti.intelligence.category'].sudo().search(
            [('active', '=', True)], order='sequence, name'
        )
        catalog = []
        for category in categories:
            subcategories = request.env['cti.intelligence.subcategory'].sudo().search(
                [('category_id', '=', category.id), ('active', '=', True)],
                order='sequence, name',
            )
            catalog.append({
                'category': category,
                'subcategories': subcategories,
            })
        return request.render('cti_core.portal_query_services', {'catalog': catalog})

    @http.route(
        '/my/consultas/<string:code>',
        type='http',
        auth='user',
        website=True,
        methods=['GET', 'POST'],
        sitemap=False,
    )
    def portal_intelligence_subcategory(self, code, **kwargs):
        subcategory = request.env['cti.intelligence.subcategory'].sudo().search(
            [
                ('code', '=', code),
                ('active', '=', True),
                ('category_id.active', '=', True),
            ],
            limit=1,
        )
        if not subcategory:
            return request.not_found()
        values = {
            'subcategory': subcategory,
            'category': subcategory.category_id,
            'phone': '',
            'phone_error': False,
            'phone_results': [],
        }
        if code == 'PHONEINT' and request.httprequest.method == 'POST':
            phone = (request.httprequest.form.get('phone') or '').strip()
            digits = re.sub(r'\D', '', phone)
            values['phone'] = digits
            if len(digits) < 7 or len(digits) > 15:
                values['phone_error'] = 'Ingresa un número válido con código de país, por ejemplo 51975709016.'
            else:
                values['phone_results'], values['phone_error'] = self._phoneinfoga_lookup('+' + digits)
            if request.httprequest.headers.get('X-Requested-With') == 'XMLHttpRequest':
                return request.make_json_response({
                    'results': values['phone_results'],
                    'error': values['phone_error'],
                })
        return request.render('cti_core.portal_intelligence_subcategory', values)

    @staticmethod
    def _phoneinfoga_lookup(phone):
        """Call the PhoneInfoga v2 API from the Odoo server."""
        # This PhoneInfoga API version requires an integer string with no symbols.
        phone_number = re.sub(r'\D', '', phone)
        params = request.env['ir.config_parameter'].sudo()
        base_url = (params.get_param('cti_core.phoneinfoga_url') or 'http://192.168.1.43:5000').rstrip('/')
        api_url = base_url if base_url.endswith('/api') else base_url + '/api'
        timeout = 35
        endpoint = api_url + '/v2/numbers'
        try:
            response = requests.post(
                endpoint, json={'number': phone_number}, timeout=timeout
            )
            response.raise_for_status()
            number_data = response.json()
            rows = [
                ('Número internacional', number_data.get('international') or number_data.get('e164')),
                ('País', number_data.get('country')),
                ('Operador', number_data.get('carrier')),
                ('Válido', number_data.get('valid')),
            ]
            for scanner in ('local',):
                endpoint = '%s/v2/scanners/%s/run' % (api_url, scanner)
                scan_response = requests.post(
                    endpoint,
                    json={'number': phone_number, 'options': {}},
                    timeout=timeout,
                )
                scan_response.raise_for_status()
                payload = scan_response.json()
                result = payload.get('result', payload)
                CtiPortalController._flatten_result(scanner, result, rows)
            display_rows = []
            for key, value in rows:
                if value in (None, '', [], {}):
                    continue
                if key == 'Válido' and isinstance(value, bool):
                    value = 'Sí' if value else 'No'
                display_rows.append((key, str(value)))
            return display_rows, False
        except requests.HTTPError as error:
            status = error.response.status_code if error.response is not None else 'desconocido'
            detail = ''
            if error.response is not None:
                try:
                    body = error.response.json()
                    detail = body.get('error') or body.get('message') or '' if isinstance(body, dict) else ''
                except ValueError:
                    detail = error.response.text[:300]
            message = 'PhoneInfoga respondió con HTTP %s en %s.' % (status, endpoint)
            if detail:
                message += ' Detalle: %s' % detail
            return [], message
        except requests.ConnectionError:
            return [], 'Odoo no pudo conectarse a %s. Verifica que ese servidor sea accesible desde Odoo.' % api_url
        except requests.Timeout:
            return [], 'PhoneInfoga tardó demasiado en responder. Intenta nuevamente.'
        except requests.RequestException:
            return [], 'Ocurrió un error al realizar la solicitud a PhoneInfoga.'
        except (ValueError, TypeError):
            return [], 'PhoneInfoga devolvió una respuesta que Odoo no pudo interpretar.'

    @staticmethod
    def _flatten_result(prefix, value, rows):
        if isinstance(value, dict):
            for key, child in value.items():
                if 'googlesearch' in key.casefold() or 'dork' in key.casefold():
                    continue
                CtiPortalController._flatten_result('%s · %s' % (prefix, key.replace('_', ' ').title()), child, rows)
        elif isinstance(value, list):
            for index, child in enumerate(value, 1):
                CtiPortalController._flatten_result('%s · %s' % (prefix, index), child, rows)
        elif value not in (None, ''):
            rows.append((prefix, value))
