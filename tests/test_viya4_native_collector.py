"""Run the downloadable preview against fake Kubernetes/OpenShift APIs."""

import base64
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tarfile
import zipfile

from fastapi.testclient import TestClient
import pytest

from app import db
from app.collector_download import viya_package
from app.main import app
from tests.support import authenticate, csrf, wait_ready

CANARY = 'PRIVATE_FIXTURE_DO_NOT_EXPORT'
CLI = '''#!/usr/bin/env python3
import sys,json,os
args=sys.argv[1:]
def emit(data): print(json.dumps(data))
if 'version' in args: emit({'serverVersion':{'gitVersion':'v1.30.0'}})
elif 'exec' in args:
 key=args[-1].split('/')[-1]
 print({'host':'ldap.example.test','port':'636','userDN':'cn=service,dc=example','baseDN':'dc=example'}[key])
elif 'configmap' in args:
 emit({'data':{'SAS_CADENCE_DISPLAY_NAME':'LTS','SAS_CADENCE_VERSION':'2026.09','SAS_ORDER_NUMBER':'ORDER9','password':os.environ['FIXTURE_MARK']}})
else:
 kind=args[args.index('get')+1]
 if os.getenv('DENY') and kind=='nodes':
  print('Forbidden',file=sys.stderr);sys.exit(1)
 name={'nodes':'node-one','namespaces':'viya','pods':'sas-cas','deployments':'sas-studio'}.get(kind,'example')
 emit({'items':[{'metadata':{'name':name,'annotations':{'private':os.environ['FIXTURE_MARK']},
 'labels':{'sas.com/component-name':'sas-studio'}},'spec':{'tls':{'key':'-----BEGIN PRIVATE KEY-----'+os.environ['FIXTURE_MARK']},
 'containers':[{'env':[{'name':'CONSUL_TOKEN','value':os.environ['FIXTURE_MARK']}]}]},
 'status':{'conditions':[{'type':'Ready','status':'True'}]}}]})
'''


def capture(tmp_path, cli='kubectl', deny=False, optional=False):
    dist = tmp_path / 'dist'
    dist.mkdir()
    with tarfile.open(fileobj=BytesIO(viya_package()[1])) as package:
        for member in package.getmembers():
            (dist / Path(member.name).name).write_bytes(package.extractfile(member).read())
    tools = tmp_path / 'bin'
    tools.mkdir()
    (tools / cli).write_text(CLI)
    (tools / cli).chmod(0o700)
    for name in ('dirname', 'python3'):
        (tools / name).symlink_to(shutil.which(name))
    cmd = [
        '/bin/sh',
        str(dist / 'collect_viya4.sh'),
        '--non-interactive',
        '--namespace',
        'viya',
        '--context',
        'qa',
    ]
    if optional:
        deployment = tmp_path / 'deployment'
        deployment.mkdir()
        (deployment / 'kustomization.yaml').write_text(
            'namespace: viya\nsecretGenerator:\n- password: ' + CANARY
        )
        payload = (
            base64.urlsafe_b64encode(
                json.dumps({'license_payload': {'orderNumber': 'ORDER9', 'private': CANARY}}).encode()
            )
            .decode()
            .strip('=')
        )
        (deployment / 'license.jwt').write_text('abc.' + payload + '.' + CANARY)
        with zipfile.ZipFile(deployment / 'project.zip', 'w') as archive:
            archive.write(deployment / 'kustomization.yaml', 'kustomization.yaml')
            archive.writestr(
                'site.yaml',
                'kind: Deployment\nmetadata: {name: demo, namespace: viya}\ncredentials: ' + CANARY,
            )
        ark = tmp_path / 'ark'
        ark.mkdir()
        (ark / 'viya_deployment_report_1.html').write_text(
            '<title>Viya Deployment Report</title><script>' + CANARY + '</script>'
        )
        (ark / 'viya_deployment_report_data_1.json').write_text(
            json.dumps({'kubernetes': {'namespace': 'viya'}, 'secrets': CANARY})
        )
        setinit = tmp_path / 'setinit.txt'
        setinit.write_text("PRODNUM001='SAS Studio';\npassword=" + CANARY)
        cmd += ['--deployment-dir', str(deployment), '--ark-dir', str(ark), '--setinit', str(setinit)]
    env = {
        **os.environ,
        'PATH': str(tools),
        'FIXTURE_MARK': CANARY,
        'SOURCE_DATE_EPOCH': '1',
        'DENY': 'yes' if deny else '',
    }
    out = tmp_path / 'bundle.tgz'
    subprocess.run([*cmd, '--output', out], check=True, env=env)
    return out, cmd, env


@pytest.mark.parametrize('cli,deny', [('kubectl', False), ('oc', True)])
def test_distribution_and_native_scope(tmp_path, cli, deny):
    path, cmd, env = capture(tmp_path, cli, deny, optional=not deny)
    with tarfile.open(path) as a:
        data = {m.name: a.extractfile(m).read() for m in a.getmembers()}
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    for raw in data.values():
        assert CANARY.encode() not in raw and b'BEGIN PRIVATE KEY' not in raw
    statuses = json.loads(data['manifest/sources.json'])['sources']
    assert statuses['kubernetes/clusterwide/json/nodes.json'] == ('inaccessible' if deny else 'completed')
    assert statuses['supplementary/ark'] == ('missing' if deny else 'completed')
    assert statuses['supplementary/proc-setinit.txt'] == ('missing' if deny else 'completed')
    ldap = data['kubernetes/viya/exec/sas-bootstrap-config_kv_read.txt']
    assert len(ldap.splitlines()) == 5 and b'userDN=cn=service,dc=example' in ldap
    if not deny:
        assert data['assets/license.jwt'].endswith(b'.\n')
        with zipfile.ZipFile(BytesIO(data['supplementary/project.zip'])) as z:
            assert all(CANARY.encode() not in z.read(n) for n in z.namelist())
    for line in data['manifest/files.jsonl'].splitlines():
        record = json.loads(line)
        raw = data[record['path']]
        assert record['sha256'] == hashlib.sha256(raw).hexdigest() and record['bytes'] == len(raw)
    other = tmp_path / 'second.tgz'
    subprocess.run([*cmd, '--output', other], env=env, check=True)
    assert other.read_bytes() == path.read_bytes()


def test_source_and_output_guards(tmp_path):
    path, cmd, env = capture(tmp_path)
    for arg in ['../bad', '/tmp/bad', '--help']:
        assert subprocess.run([*cmd, '--namespace', arg], env=env).returncode
    link = tmp_path / 'outlink'
    link.symlink_to(path)
    assert subprocess.run([*cmd, '--output', link], env=env).returncode
    unsafe = tmp_path / 'unsafe.zip'
    with zipfile.ZipFile(unsafe, 'w') as z:
        z.writestr('../outside', 'no')
    out = tmp_path / 'safe.tgz'
    subprocess.run([*cmd, '--project', unsafe, '--output', out], env=env, check=True)
    with tarfile.open(out) as a:
        assert 'supplementary/project.zip' not in a.getnames()
        assert (
            json.load(a.extractfile('manifest/sources.json'))['sources']['supplementary/project.zip']
            == 'partial'
        )


def test_native_portal_publication_and_checksum(isolated_data, tmp_path):
    path, _, _ = capture(tmp_path)
    with TestClient(app) as client:
        authenticate(client)
        package = client.get('/collectors/viya4/download')
        assert (
            package.status_code == 200
            and package.headers['x-content-sha256'] == hashlib.sha256(package.content).hexdigest()
        )
        assert client.get('/collectors/viya4/checksum').text.startswith(package.headers['x-content-sha256'])
        response = client.post(
            '/installations',
            follow_redirects=False,
            data={'csrf': csrf(client.get('/')), 'platform': 'viya4', 'name': 'Native preview'},
            files={'archive': ('native.tgz', path.read_bytes())},
        )
        assert response.status_code == 303
        ident = response.headers['location'].split('/')[-1]
        wait_ready(client, ident, timeout=90)
        job = db.get(ident)
        assert job['extracted']['facts']['identity.ldap.host']['value'] == 'ldap.example.test'
        doc = tmp_path / 'native.docx'
        doc.write_bytes(client.get(f'/installations/{ident}/reports/1').content)
        from app.platforms.viya4.validation import validate_report

        validate_report(doc, job['extracted'])
        assert client.get(f'/installations/{ident}/reports/1.pdf').content.startswith(b'%PDF')
        validator = Path('scripts/openxml/bin/Release/net8.0/Validator.dll')
        dotnet = shutil.which('dotnet') or '/opt/dotnet/dotnet'
        assert validator.is_file() and Path(dotnet).is_file(), 'The development Open XML SDK is required.'
        for target in ('Office2010', 'Microsoft365'):
            subprocess.run([dotnet, validator, doc, tmp_path / (target + '.json'), target], check=True)
        assert (
            isolated_data
            / ident
            / 'reports'
            / Path(job['versions'][0]['filename']).parent
            / 'version-snapshot.json'
        ).is_file()
