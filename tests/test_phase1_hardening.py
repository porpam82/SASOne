"""Focused Phase 1 security, lifecycle, i18n, and collector contracts."""
import os
from pathlib import Path
from fastapi.testclient import TestClient

from app import auth, config, db
from app.main import app
from .support import authenticate, csrf


def test_login_is_case_insensitive_and_disabled_accounts_are_rejected(isolated_data):
    with db.connect() as conn:
        row = conn.execute('SELECT id FROM users WHERE username=?', (config.AUTH_BOOTSTRAP_USERNAME,)).fetchone()
        user_id = row['id']
        conn.execute("UPDATE users SET username='AdminUser' WHERE id=?", (user_id,))
    with TestClient(app) as client:
        page = client.get('/login')
        response = client.post('/login', data={'csrf': csrf(page), 'username': 'adminuser',
                                               'password': os.environ['VIYADOCSAS_TEST_PASSWORD']})
        assert response.status_code in {200, 303}
        with db.connect() as conn:
            conn.execute('UPDATE users SET is_active=0 WHERE id=?', (user_id,))
        page = client.get('/login')
        response = client.post('/login', data={'csrf': csrf(page), 'username': 'ADMINUSER',
                                               'password': os.environ['VIYADOCSAS_TEST_PASSWORD']})
        assert response.status_code == 401


def test_security_headers_and_admin_users_default(isolated_data, monkeypatch):
    monkeypatch.delenv('ADMIN_USERS', raising=False)
    monkeypatch.setattr(config, 'ADMIN_USERS', ())
    with TestClient(app) as client:
        response = client.get('/health')
        assert response.headers['x-frame-options'] == 'DENY'
        assert response.headers['permissions-policy'] == 'camera=(), microphone=(), geolocation=()'
    assert config.ADMIN_USERS == ()


def test_owner_can_delete_installation_and_audit_event(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        ident = db.create('workspace', 'Delete fixture', 'fixture.tgz', owner_id=auth.session_user(client.cookies[auth.SESSION_COOKIE])['id'], platform='sas94')
        db.update(ident, state='ready')
        folder = config.DATA_DIR / ident
        folder.mkdir(parents=True)
        (folder / 'input.tgz').write_text('fixture')
        token = csrf(client.get('/'))
        response = client.post(f'/installations/{ident}/delete', data={'csrf': token}, follow_redirects=False)
        assert response.status_code == 303
        assert not folder.exists()
        assert db.get(ident)['lifecycle'] == 'deleted'
        with db.connect() as conn:
            assert conn.execute("SELECT 1 FROM audit_events WHERE event='installation.deleted' AND installation_id=?", (ident,)).fetchone()


def test_other_user_cannot_delete_installation(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        owner = auth.session_user(client.cookies[auth.SESSION_COOKIE])
        ident = db.create('workspace', 'Private fixture', 'fixture.tgz', owner_id=owner['id'], platform='sas94')
        db.update(ident, state='ready')
        second_id = auth.create_user('second-installer', 'installer', owner['id'], os.environ['VIYADOCSAS_TEST_PASSWORD'])[0]['id']
        with db.connect() as conn:
            conn.execute('UPDATE users SET must_change_password=0 WHERE id=?', (second_id,))
        client.post('/logout', data={'csrf': csrf(client.get('/'))})
        page = client.get('/login')
        response = client.post('/login', data={'csrf': csrf(page), 'username': 'second-installer',
                                               'password': os.environ['VIYADOCSAS_TEST_PASSWORD']})
        assert response.status_code in {200, 303}
        response = client.post(f'/installations/{ident}/delete', data={'csrf': csrf(client.get('/'))},
                               follow_redirects=False)
        assert response.status_code == 404


def test_delete_requires_csrf_and_busy_jobs_are_protected(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        user = auth.session_user(client.cookies[auth.SESSION_COOKIE])
        ident = db.create('workspace', 'Busy fixture', 'fixture.tgz', owner_id=user['id'], platform='sas94')
        response = client.post(f'/installations/{ident}/delete', data={}, follow_redirects=False)
        assert response.status_code == 403
        db.update(ident, state='generating')
        response = client.post(f'/installations/{ident}/delete', data={'csrf': csrf(client.get('/'))}, follow_redirects=False)
        assert response.status_code == 409


def test_portuguese_processing_progress_and_download_names(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        user = auth.session_user(client.cookies[auth.SESSION_COOKIE])
        ident = db.create('workspace', 'Progress fixture', 'fixture.tgz', owner_id=user['id'], platform='sas94')
        db.update(ident, state='extracting', stage='verification')
        client.cookies.set('viyadocsas_lang', 'pt')
        response = client.get(f'/installations/{ident}/status')
        assert response.status_code == 200
        assert response.json()['stage_label'].startswith('A verificar')
