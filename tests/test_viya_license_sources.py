import hashlib
import json

from app.platforms.viya4.collector import extract
from app.platforms.viya4.report import generate
from app.platforms.viya4.web_sources import apply_web_sources

from .test_viya_web_sources import attachment, jwt, project_zip
from .test_viya_deployment_assets import ASSET_NAME, asset_bytes


def deployment_package(order='9D3W6Q'):
    return {'facts': {'software.order_number': {'value': order, 'status': 'observed_from_deployment_package'}}}


def prepared_data(package, order='9D3W6Q'):
    data = extract(package())
    data['facts']['software.order_number'] = {'value': order, 'source': 'deployment_package', 'status': 'observed'}
    return data


def test_valid_jwt_is_structurally_read_without_payload_or_signature_exposure(package, tmp_path):
    path = tmp_path / 'synthetic-license.jwt'
    raw = jwt(order='9D3W6Q')
    path.write_bytes(raw)
    result = apply_web_sources(prepared_data(package), [attachment('license', path)],
                               deployment_package=deployment_package())
    licence = result['web_sources']['licenses'][0]
    assert licence['eligible']
    assert licence['signature_verified'] is False
    assert licence['entitlement_verified'] is False
    assert licence['source_path'] == path.name
    assert licence['source_size'] == len(raw)
    assert licence['source_sha256'] == hashlib.sha256(raw).hexdigest()
    assert result['facts']['customer.name']['value'] == ''
    assert result['facts']['software.products']['value'] == 'SAS Visual Analytics (PRODNUM001)'
    assert result['facts']['software.products']['entitlement_verified'] is False
    serialized = json.dumps(result)
    assert 'JWT_PRIVATE_SENTINEL' not in serialized
    assert 'provided-signature' not in serialized


def test_license_order_matching_deployment_asset_remains_supplementary(package, tmp_path):
    path = tmp_path / 'synthetic-license.jwt'
    path.write_bytes(jwt(order='9D3W6Q'))
    result = apply_web_sources(prepared_data(package), [attachment('license', path)],
                               deployment_package=deployment_package('9D3W6Q'))
    assert result['web_sources']['licenses'][0]['eligible']
    assert result['facts']['customer.name']['status'] == 'review'
    assert result['facts']['software.products']['status'] == 'observed'
    assert 'Entitlement independently verified: No.' in result['facts']['software.products']['note']
    assert result['web_sources']['deployment_package']['asset']['order_number'] == '9D3W6Q'


def test_project_zip_deployment_asset_supplies_order_without_runtime_namespace(package, tmp_path):
    path = project_zip(tmp_path / 'project.zip')
    with __import__('zipfile').ZipFile(path, 'a') as archive:
        archive.writestr('project/deploy/dac/' + ASSET_NAME, asset_bytes())
    result = apply_web_sources(prepared_data(package), [attachment('project_zip', path)])
    assert result['web_sources']['deployment_package']['asset']['order_number'] == 'ORDER9'
    assert result['web_sources']['deployment_package']['source'] == 'deployment_package'
    assert 'deployment.namespace' not in result['web_sources']['deployment_package']


def test_license_order_conflict_keeps_order_alternatives_and_review_candidates(package, tmp_path):
    path = tmp_path / 'synthetic-license.jwt'
    path.write_bytes(jwt(order='OTHER_ORDER'))
    result = apply_web_sources(prepared_data(package), [attachment('license', path)],
                               deployment_package=deployment_package('9D3W6Q'))
    licence = result['web_sources']['licenses'][0]
    assert not licence['eligible']
    assert result['facts']['software.order_number']['value'] == ''
    assert {item['value'] for item in result['facts']['software.order_number']['alternatives']} == {
        '9D3W6Q', 'OTHER_ORDER'}
    assert result['facts']['customer.name']['status'] == 'review'
    assert result['facts']['software.products']['status'] == 'review'


def test_multiple_contradictory_project_payloads_remain_review_candidates(package, tmp_path):
    path = project_zip(tmp_path / 'project.zip', extra={
        'project/other_license.jwt': jwt(order='OTHER_ORDER', holder='Other Customer')})
    result = apply_web_sources(prepared_data(package), [attachment('project_zip', path)])
    candidate = result['web_sources']['projects'][0]
    assert len(candidate['licenses']) == 2
    assert not candidate['eligible']
    assert any('contradictory licence payloads' in issue for issue in candidate['issues'])
    assert result['facts'].get('software.products', {}).get('status') in {None, 'review'}
    serialized = json.dumps(result)
    assert 'JWT_PRIVATE_SENTINEL' not in serialized
    assert 'provided-signature' not in serialized


def test_missing_license_does_not_create_customer_or_product_facts(package):
    result = apply_web_sources(prepared_data(package), [], deployment_package=deployment_package())
    assert result['web_sources']['licenses'] == []
    assert 'customer.name' not in result['facts']
    assert 'software.products' not in result['facts']


def test_license_customer_remains_review_while_products_are_declared(package, tmp_path):
    path = tmp_path / 'synthetic-license.jwt'
    path.write_bytes(jwt(order='9D3W6Q', holder='Unvalidated Customer', product='Unvalidated Product'))
    result = apply_web_sources(prepared_data(package), [attachment('license', path)],
                               deployment_package=deployment_package())
    customer = result['facts']['customer.name']
    assert customer['value'] == '' and customer['status'] == 'review'
    assert customer['alternatives']
    products = result['facts']['software.products']
    assert products['value'] == 'Unvalidated Product (PRODNUM001)'
    assert products['status'] == 'observed'
    assert products['entitlement_verified'] is False


def test_license_result_scan_contains_no_secret_material(package, tmp_path):
    path = tmp_path / 'synthetic-license.jwt'
    path.write_bytes(jwt(order='9D3W6Q'))
    result = apply_web_sources(prepared_data(package), [attachment('license', path)])
    serialized = json.dumps(result, sort_keys=True)
    for marker in ('JWT_PRIVATE_SENTINEL', 'provided-signature', '-----BEGIN', 'PRIVATE KEY'):
        assert marker not in serialized


def test_compatible_license_products_render_with_non_entitlement_disclosure(package, tmp_path):
    license_path = tmp_path / 'license.jwt'
    license_path.write_bytes(jwt(order='9D3W6Q', product='SAS Visual Analytics'))
    result = apply_web_sources(prepared_data(package), [attachment('license', license_path)],
                               deployment_package=deployment_package('9D3W6Q'))
    output = tmp_path / 'products.docx'
    generate(result, {}, output)
    from zipfile import ZipFile
    from lxml import etree
    with ZipFile(output) as archive:
        text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        payload = b'\n'.join(archive.read(name) for name in archive.namelist())
    assert 'Visual Analytics' in text
    assert 'Products declared in the supplied license file.' in text
    assert 'Entitlement independently verified: No.' in text
    for marker in (b'JWT_PRIVATE_SENTINEL', b'provided-signature', b'PRIVATE KEY'):
        assert marker not in payload
    assert result['web_sources']['licenses'][0]['entitlement_verified'] is False
    assert result['facts']['software.products']['entitlement_verified'] is False


def test_missing_or_incompatible_license_leaves_products_unfilled(package, tmp_path):
    from lxml import etree
    from zipfile import ZipFile
    for licence in (None, jwt(order='OTHER_ORDER')):
        data = prepared_data(package)
        attachments = []
        if licence is not None:
            path = tmp_path / 'incompatible.jwt'
            path.write_bytes(licence)
            attachments = [attachment('license', path)]
        result = apply_web_sources(data, attachments, deployment_package=deployment_package('9D3W6Q'))
        output = tmp_path / ('missing.docx' if licence is None else 'incompatible.docx')
        generate(result, {}, output)
        with ZipFile(output) as archive:
            text = ''.join(etree.fromstring(archive.read('word/document.xml')).itertext())
        assert '[LIST OF PRODUCTS INCLUDED IN THE SAS SOFTWARE ORDER]' not in text
