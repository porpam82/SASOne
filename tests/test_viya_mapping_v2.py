import json
from pathlib import Path
from zipfile import ZipFile

from lxml import etree

from app.platforms.viya4.collector import extract
from app.platforms.viya4.deployment import ark_data
from app.platforms.viya4.report import generate
from app.platforms.viya4.source_facts import resource_urls


def test_ark_real_postgres_key_is_supported(tmp_path):
    path = tmp_path / 'ark.json'
    path.write_text(json.dumps({'kubernetes': {
        'namespace': 'dac', 'dbInfo': {'sas-platform-postgres': {
            'host': 'pg.example', 'name': 'SharedServices', 'port': 5432, 'sslEnabled': True}},
        'versions': {}, 'nodes': {'items': {}},
    }}))
    assert 'host=pg.example' in ark_data(path)['database']
    assert 'port=5432' in ark_data(path)['database']


def test_http_proxy_uses_collected_ingress_host_and_explicit_path():
    resources = [{'kind': 'HTTPProxy', 'metadata': {'name': 'sas-studio-app'},
                  'spec': {'routes': [{'conditions': [{'prefix': '/SASStudio'}]},
                                      {'conditions': [{'prefix': '/SASStudio/'}]}]}}]
    urls = resource_urls(resources, 'ark.json', ingress_host='dac.example.test')
    assert [item['url'] for item in urls] == ['https://dac.example.test/SASStudio']


def test_real_collection_maps_safe_ldap_and_deployment_path(package):
    prefix = 'config/identities/sas.identities.providers.ldap.'
    data = extract(package(extra={
        'assets/site-config/vdm/resources/openldap.yaml': 'kind: Deployment\n',
        'kubernetes/viya-test/exec/consul-0/consul_sas-bootstrap-config_kv_read.txt':
            prefix + 'connection/host=ldap-svc\n' + prefix + 'connection/port=389\n' +
            prefix + 'connection/url=ldap://ldap-svc:389\n' + prefix + 'connection/startTLS.mode=none\n' +
            prefix + 'connection/userDN=[REDACTED]\n' + prefix + 'user/baseDN=ou=people,dc=example,dc=com\n' +
            prefix + 'group/baseDN=ou=groups,dc=example,dc=com\n',
    }))
    assert data['facts']['identity.provider']['value'] == 'LDAP'
    assert data['facts']['identity.authentication_methods']['value'] == 'LDAP'
    assert data['facts']['identity.ldap.type']['value'] == 'OpenLDAP'
    assert data['facts']['identity.ldap.bind_user_dn']['status'] == 'redacted'
    assert data['facts']['identity.ldap.bind_user_dn']['value'] == '[VALOR OMITIDO POR SEGURANÇA]'


def test_custom_configuration_summary_excludes_sensitive_paths(package):
    data = extract(package(extra={
        'assets/site-config/site.yaml': 'safe: true\n',
        'assets/site-config/private-key.yaml': 'privateKey: NEVER\n',
        'assets/site-config/license.yaml': 'license: NEVER\n',
    }))
    value = data['facts']['deployment.custom_configurations']['value']
    assert 'site-config/site.yaml' in value
    assert 'private-key.yaml' not in value and 'license.yaml' not in value


def test_unknown_incidents_and_validation_marker_are_neutral(package, tmp_path):
    output = tmp_path / 'report.docx'
    data = extract(package())
    generate(data, {}, output)
    with ZipFile(output) as archive:
        root = etree.fromstring(archive.read('word/document.xml'))
    text = ''.join(root.xpath('.//w:t/text()', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}))
    assert text.count('[NÃO EVIDENCIADO — NÃO FOI FORNECIDA EVIDÊNCIA DE INCIDENTES]') == 4
    assert '[AI-GENERATED — NEEDS REVIEW]' not in text
    assert 'Needs validation' in text
    with ZipFile(output) as archive:
        fields = ''.join(etree.fromstring(archive.read('word/document.xml')).xpath('.//w:instrText/text()', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}))
        footer_fields = ''.join(etree.fromstring(archive.read('word/footer1.xml')).xpath('.//w:instrText/text()', namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}))
    assert 'TOC' in fields
    assert 'PAGE' in footer_fields and 'NUMPAGES' in footer_fields
