"""Accessible rendering contracts for the SASOne interface."""
from fastapi.testclient import TestClient
from lxml import html
from app.main import app
from app import db
from .support import authenticate, csrf, package_bytes, wait_ready


def test_every_approved_page_renders_sasone_navigation(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        for path in ['/', '/installations', '/installations/new', '/reports', '/collectors', '/help', '/settings']:
            response = client.get(path)
            assert response.status_code == 200
            document = html.fromstring(response.text)
            assert document.attrib['lang'] == 'en'
            navigation = document.xpath('//nav[@aria-label="Primary navigation"]')[0]
            assert [a.text_content().strip() for a in navigation.xpath('./a')] == ['Installations', 'Collectors', 'Business Case', 'Help', 'Settings']
            assert not navigation.xpath('.//a[contains(@href,"xlsx")]')
            assert document.xpath('//*[@id="main-content"]')
            assert document.xpath('//a[@href="#main-content"]')
            assert document.xpath('//select[@data-theme-select]/option[@value="system"]')
            assert document.xpath('//img[contains(@src,"logo-sasone.png") or contains(@src,"logo-sasone-dark.png")]')
            assert not document.xpath('//script[not(@src)]')
            assert not document.xpath('//*[@onclick or @onload]')


def test_conflict_preserves_saved_and_submitted_values_without_script_execution(isolated_data):
    with TestClient(app) as client:
        authenticate(client); token = csrf(client.get('/'))
        uploaded = client.post('/installations', data={'csrf': token, 'name': 'UI fixture'}, files={'archive': ('fixture.tgz', package_bytes())})
        ident = str(uploaded.url).split('/')[-1]; wait_ready(client, ident)
        initial = db.get(ident)
        assert db.update_revision(ident, initial['revision'], answers={'customer.name': {'value': 'Current customer', 'note': 'Current note'}})
        response = client.post(f'/installations/{ident}/save', data={'csrf': token, 'revision': initial['revision'], 'customer.name': '<script>window.pwned=true</script>'})
        assert response.status_code == 409
        document = html.fromstring(response.text)
        assert not document.xpath('//script[not(@src)]')
        assert 'Current customer' in document.text_content()
        assert '&lt;script&gt;window.pwned=true&lt;/script&gt;' in response.text
        assert db.get(ident)['answers']['customer.name']['value'] == 'Current customer'


def test_detail_has_two_collapsed_cards_and_one_generate_action(isolated_data):
    with TestClient(app) as client:
        authenticate(client); token = csrf(client.get('/'))
        uploaded = client.post('/installations', data={'csrf': token}, files={'archive': ('fixture.tgz', package_bytes())})
        ident = str(uploaded.url).split('/')[-1]; wait_ready(client, ident)
        document = html.fromstring(client.get('/installations/' + ident).text)
        form = document.xpath('//form[@data-complement-form]')[0]
        assert form.attrib['action'].endswith('/generate')
        assert len(document.xpath('//details[contains(@class,"editor-card")]')) == 2
        assert not document.xpath('//details[contains(@class,"editor-card")][@open]')
        assert len(form.xpath('.//button[@type="submit"]')) == 1
        assert not document.xpath('//*[@role="tab"]')


def test_validation_error_preserves_submitted_values_in_the_form():
    from starlette.requests import Request
    from app.web.routes import _processing_progress, templates
    request = Request({'type':'http','scheme':'http','server':('testserver',80),'path':'/installations/example','root_path':'','query_string':b'','headers':[]})
    field = {'key':'document.version','label':'Document version','group':'Cover and engagement','hint':'','optional':False,'multiline':False,'required':True,'readonly':False,'depends_visible':True,'choices':[]}
    values = {'request':request,'csrf':'synthetic-token','lang':'en','t':lambda key:key,'user':{'username':'sas','must_change_password':False},
        'job':{'id':'example','name':'Current name','platform':'sas94','environment':'TEST','customer':'Example','created_at':'2026-12-10T00:00:00Z','revision':2,'versions':[],'state':'ready','answers':{},'collections':[],'attachments':{},'extracted':None,'topology':'single'},
        'progress':_processing_progress({'state':'ready'}),'groups':{'Cover and engagement':[{'field':field,'record':{'status':'missing','value':'','source':''},'answer':{}}]},'summary':{},'pending':1,'validation_error':'Invalid value.','submitted':{'document.version':'invalid <value>'},'conflict':False}
    document = html.fromstring(templates.get_template('detail.html').render(**values))
    assert 'Invalid value.' in document.text_content()
    assert document.xpath('//input[@name="document.version"]')[0].attrib['value'] == 'invalid <value>'


def test_business_case_is_admin_only_and_help_has_showcase(isolated_data, monkeypatch):
    with TestClient(app) as client:
        authenticate(client)
        monkeypatch.setattr('app.config.ADMIN_USERS', ('sas',))
        response = client.get('/business-case')
        assert response.status_code == 200
        assert 'Interactive Value' not in response.text
        assert 'ROI Calculator' in response.text
        assert 'Business Case' in response.text
        portuguese = client.get('/business-case?lang=pt')
        assert portuguese.status_code == 200
        assert 'Caso de Negócio' in portuguese.text and 'Calculador de ROI' in portuguese.text
        help_page = client.get('/help?lang=en')
        assert help_page.status_code == 200
        assert 'Sample report previews' not in help_page.text
        assert 'workflow-visual' in help_page.text
        assert help_page.text.count('data-workflow-step=') == 4
        assert '01' in help_page.text and 'Download Word &amp; PDF' in help_page.text
        assert 'Delivery Impact' in response.text
        assert 'Actionable Rollout Recommendations' in response.text
        assert response.text.count('data-business-tab=') == 3
        from lxml import html as lxml_html
        for page, title in [(response, 'Portal Adoption'), (portuguese, 'Adoção do Portal')]:
            document = lxml_html.fromstring(page.content.decode('utf-8'))
            tab, = document.xpath('//button[@data-business-tab="adoption"]')
            assert tab.text_content() == title
            panel, = document.xpath('//*[@id=$id and @hidden]', id=tab.get('aria-controls'))
            assert len(panel.xpath('.//article')) == 5
            countries = set(panel.xpath('.//g[path]/@data-country'))
            assert {'PT','US','GB','DE','FR','ES','BR','ZA','IN','SG','JP','AU','AE'} <= countries
            assert 'AQ' not in countries
            assert not document.xpath('//*[@data-country-marker="UNKNOWN"] | //*[@style] | //script[not(@src)]')
        monkeypatch.setattr('app.config.ADMIN_USERS', ())
        from app import db
        with db.connect() as conn:
            conn.execute("UPDATE users SET role='installer' WHERE username='sas'")
        denied = client.get('/business-case')
        assert denied.status_code == 403
        regular_help = client.get('/help?lang=en')
        assert 'Business Case' not in regular_help.text
        assert [a.text_content().strip() for a in lxml_html.fromstring(regular_help.text).xpath('//nav[@aria-label="Primary navigation"]/a')] == ['Installations', 'Collectors', 'Help', 'Settings']


def test_saved_team_profile_prefills_new_installation_and_country_is_optional(isolated_data):
    from app.preferences import load
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/settings'))
        saved = client.post('/settings/preferences', data={
            'csrf': token, 'home_country': 'PT', 'document_author': 'SAS Operator',
            'contact_name': ['Ana Silva', 'Bruno Costa'],
            'contact_role': ['SAS Architect', 'Technical Lead'],
        })
        assert saved.status_code == 200
        from app import db
        with db.connect() as conn:
            user_id = conn.execute('SELECT id FROM users LIMIT 1').fetchone()[0]
        pref = load(user_id)
        assert pref['home_country'] == 'PT'
        assert [c['name'] for c in pref['team_profile']['contacts']] == ['Ana Silva', 'Bruno Costa']
        page = client.get('/installations/new')
        assert page.status_code == 200
        assert page.text.count('value="Ana Silva"') == 1
        assert page.text.count('value="Bruno Costa"') == 1
        assert 'value="SAS Operator"' in page.text
        token = csrf(client.get('/settings'))
        client.post('/settings/preferences', data={'csrf': token, 'home_country': '', 'document_author': ''})
        assert 'home_country' not in load(user_id)


def test_micro_frontend_contracts_are_present():
    from app.web.i18n import TRANSLATIONS
    assert TRANSLATIONS['en']['per_upload'] == 'per upload'
    assert TRANSLATIONS['pt']['per_upload'] == 'por carregamento'
    css = open('app/web/static/style.css').read()
    assert '.portal-repeatable[data-repeatable="engagement.support_cases"] table' in css
    assert '.eyebrow' in css and 'text-transform:uppercase' in css
    assert '<td><div class="download-links">' in open('app/web/templates/detail.html').read()
