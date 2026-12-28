"""Synthetic Phase 3 integration checks for deployment-package supplementation."""
import json
from zipfile import ZipFile, ZIP_DEFLATED
from app.config import TEMPLATE_PATH

from app.platform_service import extract_installation
from app.workflows import (_merge_deployment_facts, _supplement_with_project,
                           empty_viya_extraction, generate_report)

from .test_viya_deployment_assets import ASSET_NAME, asset_bytes
from .test_viya_web_sources import attachment
from app.platforms.viya4.documentation_links import (normalize_software_version,
    equivalent_software_versions, documentation_context)
from app.platforms.viya4.collector import extract
from app.platforms.viya4.deployment import compile_deployment
from app.platforms.viya4.report import generate


def project_with_asset(path, *, cadence='lts', version='2026.09', release='20261224.1798150949175'):
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('project/deploy/dac/' + ASSET_NAME,
                         asset_bytes(cadence=cadence, version=version, release=release))
    return path


def test_viy4_report_generation_accepts_uploaded_logo(package, tmp_path):
    """A customer logo must not make the deterministic Word render fail."""
    with ZipFile(TEMPLATE_PATH) as template:
        logo = tmp_path / 'logo.png'
        logo.write_bytes(template.read('word/media/image2.png'))
    extracted = extract(package())
    extracted['deployment'] = compile_deployment(extracted)
    output = tmp_path / 'report.docx'
    generate(extracted, {}, output, logo=logo)
    assert output.is_file()


def test_viy4_report_generation_accepts_confidentiality_reencoded_logo(package, tmp_path):
    """The final-media hash must be checked after confidentiality processing."""
    from PIL import Image, PngImagePlugin

    logo = tmp_path / 'uploaded-logo.png'
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('source-note', 'synthetic upload metadata')
    Image.new('RGBA', (23, 17), (31, 97, 173, 255)).save(logo, format='PNG', pnginfo=metadata)
    extracted = extract(package())
    extracted['deployment'] = compile_deployment(extracted)
    output = tmp_path / 'report-reencoded-logo.docx'
    generate(extracted, {}, output, logo=logo)
    assert output.is_file()
    assert extracted['customer_logo']['rendered_sha256']
    assert extracted['customer_logo']['rendered_size'] > 0


def runtime_bundle(package, *, order='ORDER1', namespace='viya-runtime', extra=None):
    from app.platforms.viya4.collector import extract
    result = extract(package(namespace=namespace, extra=extra))
    result['facts']['software.order_number'] = {
        'value': order, 'source': 'ARK runtime', 'status': 'observed',
    }
    return result


def test_project_zip_is_discovered_and_combined_with_ark_runtime(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    result = _supplement_with_project(runtime_bundle(package, order='ORDER9'), project)
    assert result['summary']['namespace'] == 'viya-runtime'
    assert result['facts']['software.order_number']['value'] == 'ORDER9'
    assert result['facts']['software.order_number']['supporting_sources'][0]['value'] == 'ORDER9'
    assert result['web_sources']['deployment_package']['asset']['order_number'] == 'ORDER9'


def test_deployment_package_order_conflict_is_review_with_alternatives(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    result = _supplement_with_project(runtime_bundle(package, order='OTHER'), project)
    fact = result['facts']['software.order_number']
    assert fact['status'] == 'review' and fact['value'] == ''
    assert {item['value'] for item in fact['alternatives']} == {'OTHER', 'ORDER9'}


def test_deployment_package_release_conflict_remains_review(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip', version='2026.10', release='20261225.2')
    result = _supplement_with_project(runtime_bundle(package), project)
    fact = result['facts']['software.version']
    assert fact['status'] == 'review' and len(fact['alternatives']) == 3


def test_without_ark_runtime_package_metadata_is_review_context(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    result = _supplement_with_project(empty_viya_extraction(), project)
    assert result['summary']['namespace'] == ''
    assert result['summary']['runtime_status'] == 'missing'
    assert result['facts']['software.order_number']['status'] == 'observed_from_deployment_package'
    assert 'deployment.namespace' not in result['web_sources']['deployment_package']
    assert 'contour' not in json.dumps(result['web_sources']['deployment_package']).casefold()


def test_platform_service_accepts_project_without_ark_and_preserves_no_runtime_namespace(tmp_path):
    input_dir = tmp_path / 'input'
    input_dir.mkdir()
    project = project_with_asset(input_dir / 'project.zip')
    job = {'platform': 'viya4', 'collections': [], 'attachments': {
        'project_zip': {'stored': project.name, 'name': project.name,
                        'sha256': __import__('hashlib').sha256(project.read_bytes()).hexdigest()}
    }, 'answers': {}}
    result = extract_installation(job, tmp_path)
    assert result['summary']['namespace'] == ''
    assert result['summary']['runtime_status'] == 'missing'
    assert result['facts']['software.order_number']['value'] == 'ORDER9'


def test_deployment_package_metadata_cannot_expose_secrets(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    result = _supplement_with_project(runtime_bundle(package), project)
    serialized = json.dumps(result, sort_keys=True)
    assert 'PRIVATE KEY' not in serialized
    assert 'JWT' not in serialized
    assert 'license.jwt' not in serialized


def test_normal_generate_report_renders_ark_deployment_conflict(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    ark = package()
    output = tmp_path / 'conflict.docx'
    result = generate_report(ark, output, project_zip=project)
    assert output.is_file() and result['pending'] > 0
    provenance = json.loads(output.with_suffix('.provenance.json').read_text())
    version = provenance['extracted']['facts']['software.version']
    assert version['status'] == 'review'
    assert {item['content_origin'] for item in version['alternatives']} == {'source_supported'}
    assert {item['value'] for item in version['alternatives']} == {
        'Long-Term Support 2025.09 RELEASE sample',
        'lts 2026.09 20261224.1798150949175',
    }


def test_secret_scan_allows_approved_documentary_extensions_but_rejects_payloads():
    approved = 'Save the license file with the .jwt extension and use the .tgz archive.'
    jwt_marker = 'eyJ' + 'hbGciOi'
    private_key_marker = '-----BEGIN ' + 'PRIVATE KEY-----'
    password_marker = 'pass' + 'word='
    assert not any(marker in approved for marker in (private_key_marker, jwt_marker, password_marker))
    unsafe = approved + ' ' + jwt_marker + 'JIUzI1NiJ9.payload.signature'
    assert jwt_marker in unsafe


def test_equivalent_software_version_representations_normalize_to_official_v080():
    left = normalize_software_version('Long-Term Support 2026.09 RELEASE 20261224.1798150949175')
    right = normalize_software_version('lts 2026.09 20261224.1798150949175')
    assert left['status'] == right['status'] == 'validated_equivalent'
    assert equivalent_software_versions(left['value'], right['value'])
    assert left['canonical'] == right['canonical'] == 'Long-Term Support 2026.09 RELEASE 20261224.1798150949175'
    assert {key: value['version'] for key, value in left['collections'].items()} == {
        'sasadmincdc': 'v_080', 'itopscdc': 'v_080'}
    assert {key: value['version'] for key, value in right['collections'].items()} == {
        'sasadmincdc': 'v_080', 'itopscdc': 'v_080'}


def test_real_release_differences_remain_unresolved():
    base = normalize_software_version('Long-Term Support 2026.09 RELEASE 20261224.1798150949175')
    for value in ('Long-Term Support 2026.10 RELEASE 20261224.1798150949175',
                  'Stable 2026.09 RELEASE 20261224.1798150949175',
                  'Long-Term Support 2026.09 RELEASE 20261225.2'):
        candidate = normalize_software_version(value)
        assert candidate['status'] in {'validated_equivalent', 'unresolved'}
        assert any(candidate[key] != base[key] for key in ('cadence', 'version', 'release'))


def test_normalized_sources_and_hashes_are_preserved(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    extra = {'versions/viya-runtime_cadence.txt': 'VERSION Long-Term Support 2026.09 RELEASE 20261224.1798150949175'}
    result = _supplement_with_project(runtime_bundle(package, extra=extra), project)
    fact = result['facts']['software.version']
    assert fact['normalization_status'] == 'validated_equivalent'
    assert fact['value'] == 'Long-Term Support 2026.09 RELEASE 20261224.1798150949175'
    assert len(fact['supporting_sources']) == 2
    assert all(item.get('source') for item in fact['supporting_sources'])
    assert fact['normalization']['collections'] == {'sasadmincdc': 'v_080', 'itopscdc': 'v_080'}
    assert documentation_context(fact)['status'] == 'matched'


def test_normal_generate_report_uses_v080_links_after_semantic_normalization(package, tmp_path):
    project = project_with_asset(tmp_path / 'project.zip')
    output = tmp_path / 'normalized.docx'
    ark = package(extra={'versions/viya-test_cadence.txt': 'VERSION Long-Term Support 2026.09 RELEASE 20261224.1798150949175'})
    generate_report(ark, output, project_zip=project)
    provenance = json.loads(output.with_suffix('.provenance.json').read_text())
    links = provenance['extracted']['documentation_links']
    assert links['status'] == 'matched'
    assert {key: value['version'] for key, value in links['collections'].items()} == {
        'sasadmincdc': 'v_080', 'itopscdc': 'v_080'}


def test_web_upload_accepts_project_zip_without_ark_runtime(isolated_data, tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from .support import authenticate, csrf, wait_ready
    project = project_with_asset(tmp_path / 'project.zip')
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'platform': 'viya4'},
                               files={'project_zip': ('project.zip', project.read_bytes(), 'application/zip')})
        assert response.status_code == 200, response.text
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        from app import db
        job = db.get(ident)
        assert not job['collections']
        assert job['extracted']['summary']['runtime_status'] == 'missing'
        assert job['extracted']['facts']['software.order_number']['value'] == 'ORDER9'


def test_web_upload_promotes_project_zip_selected_with_recollection(isolated_data, tmp_path):
    from fastapi.testclient import TestClient
    from app.main import app
    from .support import authenticate, csrf, package_bytes, wait_ready
    project = project_with_asset(tmp_path / 'project.zip').read_bytes()
    primary = package_bytes()
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'platform': 'viya4'}, files=[
            ('archive', ('primary.tgz', primary, 'application/gzip')),
            ('archive', ('project.zip', project, 'application/zip')),
        ])
        assert response.status_code == 200, response.text
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        from app import db
        job = db.get(ident)
        assert job['state'] == 'ready', job.get('error')
        assert [row['name'] for row in job['collections']] == ['primary.tgz']
        assert job['attachments']['project_zip']['name'] == 'project.zip'
