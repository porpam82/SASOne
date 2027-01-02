import json
from pathlib import Path

from fastapi.testclient import TestClient
from lxml import html
import pytest

from app import db, config
from app.main import app
from app.version_compare import snapshot, compare, load_snapshot
from tests.support import authenticate


@pytest.mark.parametrize('platform', ['sas94', 'viya4'])
def test_facts_answers_and_private_projection(platform):
    def view(host, version):
        facts = {
            'software.version': {'value': version},
            'identity.ldap.bind_user_dn': {'value': 'secret-dn'},
            'urls.studio': {'value': 'https://studio.example.test/app?token=CANARY'},
        }
        return snapshot(
            {
                'platform': platform,
                'answers': {
                    'deployment.environment': {'value': 'Test' if version == 'M8' else 'Production'},
                    'password': 'CANARY',
                    'engagement.issues_encountered': 'CANARY',
                },
                'extracted': {
                    'facts': facts if platform == 'viya4' else [],
                    'nodes': [{'name': host}] if platform == 'viya4' else [],
                    'hosts': [{'hostname': host}] if platform == 'sas94' else [],
                    '_web_coverage': {
                        'fields': [
                            {
                                'normalized_field': 'servers[].summary.sas_release',
                                'value': version,
                                'status': 'observed',
                            }
                        ]
                    },
                },
            },
            {'unresolved': 3},
        )

    v1 = view('host-a', 'M8')
    v2 = view('host-b', 'M9')
    assert all(x not in json.dumps(v1) for x in ('CANARY', 'secret-dn'))
    groups, totals = compare(v1, v2)
    assert totals['changed'] >= 3 and groups['deployment'][1]['key'] == 'release'
    assert groups['answers'][0]['old'] == ['Test']


def test_legacy_manifest_only(tmp_path):
    result = load_snapshot(
        tmp_path, {'number': 1, 'manifest': {'platform': 'viya4', 'unresolved': 11}}, 'viya4'
    )
    assert result['pending'] == 11 and result['confirmed'] is None


def test_legacy_shared_directory_selects_only_versioned_provenance(tmp_path):
    (tmp_path / 'provenance.json').write_text(json.dumps({'answers': {'deployment.environment': 'Other'}}))
    (tmp_path / 'v1-provenance.json').write_text(json.dumps({'answers': {'deployment.environment': 'Test'}}))
    result = load_snapshot(tmp_path, {'number': 1, 'filename': 'v1.docx', 'unresolved': 4}, 'viya4')
    assert result['fields']['answer_environment'] == ['Test']


@pytest.mark.parametrize('platform', ['sas94', 'viya4'])
def test_owned_history_controls(isolated_data, platform):
    with TestClient(app) as client:
        authenticate(client)
        with db.connect() as conn:
            user = conn.execute('select id from users limit 1').fetchone()[0]
        ident = db.create('qa', 'History', 'case.tgz', owner_id=user, platform=platform)
        base = f'/installations/{ident}/compare'
        assert client.get(base).status_code == 404
        for n in (1, 2):
            name = f'v{n}-test'
            directory = isolated_data / ident / 'reports' / name
            directory.mkdir(parents=True)
            data = {
                'platform': platform,
                'extracted': {},
                'answers': {'deployment.environment': 'Test' if n == 1 else 'Production'},
            }
            file = directory / ('provenance.json' if n == 1 else 'version-snapshot.json')
            file.write_text(json.dumps(data if n == 1 else snapshot(data, {'unresolved': 2})))
            with db.connect() as conn:
                conn.execute(
                    'insert into versions (installation_id,number,created_at,filename,unresolved,answers,manifest) values (?,?,?,?,?,?,?)',
                    (ident, n, db.now(), name + '/report.docx', n, '{}', '{}'),
                )
        for lang, label in [('pt', 'Comparar versões'), ('en', 'Compare versions')]:
            page = client.get(base + '?lang=' + lang)
            assert (
                page.status_code == 200
                and label in page.text
                and 'Test' in page.text
                and 'Production' in page.text
            )
            assert not html.fromstring(page.content).xpath('//*[@style] | //script[not(@src)]')
        assert client.get(base + '?from=2&to=1&show=all').status_code == 200
        for query, status in [('from=1&to=1', 400), ('from=no', 400), ('from=3', 404)]:
            assert client.get(base + '?' + query).status_code == status
        with db.connect() as conn:
            conn.execute('update installations set owner_id=NULL where id=?', (ident,))
        assert client.get(base).status_code == 404
