"""Browser checks for the simplified SASOne interface."""
from datetime import datetime, timezone
import hashlib, os, secrets, socket, subprocess, sys, tempfile, time
from pathlib import Path
from zipfile import ZipFile
import io
from lxml import etree
import httpx
import pytest
from ..support import package_bytes


def _login(page, base, password):
    page.goto(base + '/login')
    page.get_by_label('Username', exact=True).fill('sas')
    page.get_by_label('Password', exact=True).fill(password)
    page.get_by_role('button', name='Sign in', exact=True).click()


@pytest.mark.e2e
def test_sasone_browser_workflow(pytestconfig):
    pytest.importorskip("playwright")
    from playwright.sync_api import expect, sync_playwright
    root = pytestconfig.rootpath
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    initial = 'synthetic-initial-' + secrets.token_urlsafe(24)
    password = 'synthetic-changed-' + secrets.token_urlsafe(24)
    with tempfile.TemporaryDirectory(prefix='sasone-browser-') as data_dir:
        server = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', str(port)], cwd=root,
            env={**os.environ, 'DATA_DIR': data_dir, 'COOKIE_SECURE':'false', 'REQUIRE_EXISTING_DATA':'false', 'AUTH_BOOTSTRAP_USERNAME':'sas', 'AUTH_BOOTSTRAP_PASSWORD':initial}, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                try:
                    if httpx.get(base + '/health').status_code == 200: break
                except httpx.HTTPError: pass
                time.sleep(.2)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True)
                page = browser.new_page(accept_downloads=True)
                errors=[]; page.on('pageerror', lambda error: errors.append(str(error)))
                page.goto(base); expect(page).to_have_url(base + '/login'); _login(page, base, initial)
                expect(page).to_have_url(base + '/account/password')
                page.get_by_label('Current password', exact=True).fill(initial)
                page.get_by_label('New password', exact=True).fill(password)
                page.get_by_label('Confirm new password', exact=True).fill(password)
                page.get_by_role('button', name='Save password', exact=True).click(); expect(page).to_have_url(base + '/login')
                _login(page, base, password); expect(page).to_have_url(base + '/')
                navigation = page.get_by_role('navigation', name='Primary navigation')
                expect(navigation.get_by_role('link')).to_have_text(['Installations','Collectors','Business Case','Help','Settings'])
                page.get_by_role('link', name='New installation', exact=True).click()
                expect(page.locator('[data-viya-questionnaire]')).to_be_visible()
                expect(page.locator('[name="cluster.infrastructure_as_code_owner"]')).to_be_visible()
                page.locator('[name="cluster.infrastructure_as_code"]').select_option('Yes')
                page.locator('[name="cluster.infrastructure_as_code_owner"]').select_option('Customer')
                page.get_by_label('Customer name required', exact=True).fill('Browser Customer')
                page.locator('[data-viya-questionnaire] select[name="deployment.environment"]').select_option('Production')
                page.get_by_label('SAS solution required', exact=True).fill('SAS Viya')
                page.get_by_label('Installation start date required', exact=True).fill('2026-12-01')
                page.get_by_label('Installation end date required', exact=True).fill('2026-12-28')
                page.get_by_label('Shared or Dedicated Kubernetes cluster required', exact=True).select_option('Dedicated')
                page.get_by_label('Application exposure required', exact=True).select_option('Private')
                page.get_by_label('SAS Util required', exact=True).fill('UTILLOC observed')
                page.get_by_label('Kubernetes deployment account required', exact=True).fill('sas-deployer')
                page.get_by_label('Deployment server required', exact=True).fill('deploy.example.test')
                page.locator('#name').fill('Browser SASOne installation')
                page.locator('#archive').set_input_files({'name':'cluster.tgz','mimeType':'application/gzip','buffer':package_bytes()})
                page.get_by_role('button', name='Load and process', exact=True).click()
                report_versions = page.get_by_label('Report versions')
                expect(page.get_by_role('link', name='Download Word', exact=True)).to_be_visible(timeout=60000)
                expect(report_versions.get_by_role('link', name='Word', exact=True)).to_be_visible(timeout=60000)
                assert len(page.locator('details.editor-card').all()) == 2
                assert not page.locator('details.editor-card[open]').count()
                assert not page.locator('[role=tab]').count()
                with page.expect_download() as download: report_versions.get_by_role('link', name='Word', exact=True).click()
                report = Path(download.value.path()).read_bytes(); assert report.startswith(b'PK')
                with ZipFile(io.BytesIO(report)) as archive:
                    text=''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
                assert 'Browser Customer' in text
                assert 'SAS Viya' in text
                page.goto(base + '/language/pt?next=/'); expect(page).to_have_url(base + '/')
                assert page.locator('html').get_attribute('lang') == 'pt'
                page.goto(base + '/installations/new')
                page.locator('[data-platform-choice][value="sas94"]').check()
                expect(page.locator('[data-sas94]')).to_be_visible()
                expect(page.locator('[name="customer.name"][data-sas94-control]')).to_be_visible()
                expect(page.locator('[name="deployment.environment"][data-sas94-control]')).to_be_visible()
                expect(page.locator('[name="document.author"][data-sas94-control]')).to_be_visible()
                expect(page.locator('[name="identity.customer_website"][data-sas94-control]')).to_be_visible()
                assert page.locator('[name="engagement.customer_contacts__0"]').count() == 1
                assert page.locator('[name="engagement.sas_contacts__0"]').count() == 1
                assert page.locator('[data-sas94] [name="document.distribution__0"]').count() == 1
                assert page.locator('details.optional-details[open]').count() == 0
                assert not errors, errors
                browser.close()
        finally:
            server.terminate(); server.wait(timeout=20)
