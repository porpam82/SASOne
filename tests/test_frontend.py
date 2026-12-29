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
            assert [a.text_content().strip() for a in navigation.xpath('./a')] == ['Installations', 'Collectors', 'Help', 'Settings']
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
