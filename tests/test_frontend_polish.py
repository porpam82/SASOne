"""Focused regressions for the simplified SASOne web surface."""
from io import BytesIO
from zipfile import ZipFile

from fastapi.testclient import TestClient

from app.main import app
from .support import authenticate, csrf, package_bytes, wait_ready


def test_report_bundle_contains_validated_word_and_pdf(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'name': 'Bundle fixture'},
                               files={'archive': ('cluster.tgz', package_bytes())})
        ident = str(response.url).rsplit('/', 1)[-1]
        wait_ready(client, ident)
        bundle = client.get(f'/installations/{ident}/reports/1.zip')
        assert bundle.status_code == 200
        assert bundle.headers['content-type'].startswith('application/zip')
        with ZipFile(BytesIO(bundle.content)) as archive:
            names = archive.namelist()
            assert any(name.endswith('.docx') for name in names)
            assert any(name.endswith('.pdf') for name in names)
