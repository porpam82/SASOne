"""Regression coverage for the SASOne web shell."""
from lxml import html
from starlette.testclient import TestClient
from app.main import app
from app import db
from .support import authenticate, csrf, package_bytes, wait_ready


def test_sasone_navigation_and_new_viya_questionnaire(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        page = html.fromstring(client.get('/installations/new').text)
        assert page.get('lang') == 'en'
        assert [link.text_content().strip() for link in page.xpath('//nav[@aria-label="Primary navigation"]/a')] == [
            'Installations', 'Collectors', 'Business Case', 'Help', 'Settings']
        names = {node.get('name').rsplit('__', 1)[0] for node in page.xpath('//section[@data-viya-questionnaire]//*[@name]')}
        assert 'cluster.infrastructure_as_code_owner' in names
        assert not {'identity.provider', 'identity.authentication_methods', 'deployment.sas_work',
                     'deployment.cas_disk_cache', 'security.ingress_tls_certificate',
                     'urls.opensearch_dashboards', 'urls.grafana'} & names
        zone = page.xpath('//input[@name="cluster.availability_zone_scope"]')[0]
        assert zone.get('value') == '0'
        assert not page.xpath('//nav[@aria-label="Primary navigation"]//a[contains(@href,"/reports")]')


def test_language_toggle_sets_cookie_and_detail_has_two_collapsed_editor_cards(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        response = client.get('/language/pt?next=/installations/new', follow_redirects=False)
        assert response.status_code == 303 and 'sasone_lang=pt' in response.headers['set-cookie']
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'name': 'SASOne UI'},
                               files={'archive': ('fixture.tgz', package_bytes())})
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        page = html.fromstring(client.get('/installations/' + ident).text)
        cards = page.xpath('//details[contains(@class,"editor-card")]')
        assert len(cards) == 2 and all('open' not in card.attrib for card in cards)
        assert not page.xpath('//*[@role="tab"]')


def test_standard_report_download_name_uses_customer_and_environment(isolated_data):
    from app.web.routes import _report_download_name
    assert _report_download_name({'platform': 'viya4', 'customer': 'Acme / North', 'environment': 'TEST', 'answers': {}}, 2, 'docx') == 'SAS® Viya 4 Acme - North - TEST - Post-Engagement Implementation Report v2.00.docx'
