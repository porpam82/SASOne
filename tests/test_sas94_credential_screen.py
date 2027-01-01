"""Portable collector and server checks using synthetic credentials only."""
import os
from pathlib import Path
import subprocess

import pytest

from app.redaction import redact, sanitize_value

SCRIPTS = Path(__file__).resolve().parents[1] / 'collectors/sas94'


def screen(tmp_path, text, kind):
    result = subprocess.run(['awk', '-v', f'kind={kind}', '-f', SCRIPTS/'sas94_json.awk',
                             '-f', SCRIPTS/'protect_sas94_source.awk'], input=text,
                            text=True, capture_output=True, check=True,
                            env=dict(os.environ, S94_CHANGED=str(tmp_path/'changed')))
    return result.stdout.strip()


@pytest.mark.parametrize('key', '''keystorePass truststorePass certificateKeystorePassword SSLPVTKEYPASS
    SSLPKCS12PASS servpass SERVERPASS SERVICEPASS keypass agent.setup.camPword LDAP_PRIV_PW AD_PRIV_PW
    EMAILPW SSLKEYRINGPW OAPW UAPW pw sapw trustedpw sas.web.smtp.pw GEMFIRE_LICENCE_KEY encryptkey
    oauth_bearer pw.sas.keystore.key pwd password'''.split())
def test_credential_fields(tmp_path, key):
    value = 'fixture-marker!'
    assignment = f'{key}={value}'
    assert value not in screen(tmp_path, assignment, 'properties')
    assert value not in redact(assignment)
    assert value not in str(sanitize_value({key: value}))


@pytest.mark.parametrize('kind,pattern', [
    ('cfg', '-sp marker'),
    ('xml', '<EMAILPW>marker</EMAILPW>'),
    ('conf', 'RequestHeader set Authorization "Basic marker"'),
    ('conf', '//fixture/share /mnt cifs user=app,password=marker,ro 0 0'),
    ('service_control', 'Environment="DB_PASSWORD=marker"'),
])
def test_other_secret_contexts(tmp_path, kind, pattern):
    assert 'marker' not in screen(tmp_path, pattern, kind)


@pytest.mark.parametrize('kind,wrapper', [('cfg', '{}'), ('shell_env', 'USERMODS_OPTIONS="{}"')])
def test_independent_safe_flags(tmp_path, kind, wrapper):
    flags = '-SSPI -SSLCERTLOC /cert -SSLPVTKEYPASS marker! -SSLCALISTLOC /list'
    assert screen(tmp_path, wrapper.format(flags), kind) == wrapper.format(flags.replace(' -SSLPVTKEYPASS marker!', ''))


@pytest.mark.parametrize('key', ['bypass', 'BypassMFAGroup', 'compass', 'sspi'])
def test_non_credentials(tmp_path, key):
    value = f'{key}=enabled'
    assert redact(value) == value
    assert sanitize_value({key: 'enabled'}) == {key: 'enabled'}
    assert screen(tmp_path, value, 'properties') == value


@pytest.mark.parametrize('digit', range(10))
def test_encoded_secret_in_prose(digit):
    assert redact(f'prefix {{sas00{digit}}}ABC+/= suffix') == 'prefix [REDACTED] suffix'


def test_sas_option_starts_at_a_token_boundary():
    text = 'example-pod-5f5pw    Running'
    assert redact(text) == text
    assert redact('OPTS="-SSLPVTKEYPASS fixture-value -SSPI"') == 'OPTS="-SSLPVTKEYPASS [REDACTED] -SSPI"'


@pytest.mark.parametrize('name', ['SmHost.conf', 'secure.file', 'jmx.password', 'agent.scu', 'passwd.lsfuser',
                                  'lsfuser.passwd', '.authinfo', 'APP.AUTHINFO', 'key.sas.enc', 'url_list.txt',
                                  'manualAppContentSetup.sh', 'manualContent.bat'])
def test_credential_file_filter(name):
    result = subprocess.run(['sh', '-c', '. "$1"; report_file_allowed "$2" cfg', 'test',
                             SCRIPTS/'discovery_sas94.sh', name])
    assert result.returncode == 1
