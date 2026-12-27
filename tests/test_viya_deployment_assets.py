import io
import tarfile
from zipfile import ZipFile, ZIP_DEFLATED

import pytest

from app.platforms.viya4.source_facts import (
    compare_deployment_asset_metadata,
    inspect_deployment_package,
    parse_deployment_asset_name,
    read_deployment_cadence,
)


ASSET_NAME = 'SASViyaV4_ORDER9_lts_2026.09_20261224.1798150949175_deploymentAssets_1.tgz'


def asset_bytes(*, cadence='lts', version='2026.09', release='20261224.1798150949175'):
    cadence_yaml = f'''apiVersion: orchestration.sas.com/v1
kind: Cadence
metadata:
  name: cadence
spec:
  displayName: Long-Term Support {version}
  name: {cadence}
  release: "{release}"
  version: "{version}"
'''.encode()
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as archive:
        info = tarfile.TarInfo('sas-bases/.orchestration/cadence.yaml')
        info.size = len(cadence_yaml)
        archive.addfile(info, io.BytesIO(cadence_yaml))
        readme = b'public deployment asset metadata only\n'
        info = tarfile.TarInfo('sas-bases/README.md')
        info.size = len(readme)
        archive.addfile(info, io.BytesIO(readme))
    return stream.getvalue()


def write_asset(tmp_path, name=ASSET_NAME, **kwargs):
    path = tmp_path / name
    path.write_bytes(asset_bytes(**kwargs))
    return path


def test_valid_deployment_asset_name_exposes_only_non_sensitive_metadata():
    result = parse_deployment_asset_name(ASSET_NAME)
    assert result == {
        'order_number': 'ORDER9',
        'cadence': 'lts',
        'version': '2026.09',
        'release': '20261224.1798150949175',
        'release_timestamp': '20261224.1798150949175',
        'filename': ASSET_NAME,
    }


@pytest.mark.parametrize('name', ['deployment.tgz', 'SASViyaV4_ORDER_lts_2026_deploymentAssets.tgz'])
def test_invalid_deployment_asset_name_is_rejected(name):
    with pytest.raises(ValueError, match='filename'):
        parse_deployment_asset_name(name)


def test_valid_cadence_metadata_has_hash_and_logical_path():
    raw = b'''apiVersion: orchestration.sas.com/v1\nkind: Cadence\nspec:\n  name: lts\n  version: "2026.09"\n  release: "20261224.1798150949175"\n'''
    result = read_deployment_cadence(raw)
    assert result['cadence'] == 'lts'
    assert result['version'] == '2026.09'
    assert result['release'] == '20261224.1798150949175'
    assert result['path'] == 'sas-bases/.orchestration/cadence.yaml'
    assert len(result['sha256']) == 64


def test_cadence_required_keys_are_rejected():
    raw = b'apiVersion: v1\nkind: Cadence\nspec:\n  name: lts\n  version: "2026.09"\n'
    with pytest.raises(ValueError, match='missing'):
        read_deployment_cadence(raw)


def test_filename_and_yaml_divergence_is_preserved():
    filename = parse_deployment_asset_name(ASSET_NAME)
    cadence = read_deployment_cadence(
        b'''apiVersion: v1\nkind: Cadence\nspec:\n  name: stable\n  version: "2026.10"\n  release: "20261225.2"\n''')
    result = compare_deployment_asset_metadata(filename, cadence)
    assert result['status'] == 'review'
    assert result['conflicts'] == ['cadence', 'version', 'release']


def test_tgz_filename_and_yaml_divergence_keeps_both_version_candidates(tmp_path):
    path = write_asset(tmp_path, cadence='stable', version='2026.10', release='20261225.2')
    result = inspect_deployment_package(path)
    fact = result['facts']['software.version']
    assert fact['value'] == ''
    assert fact['status'] == 'review'
    assert {item['value'] for item in fact['alternatives']} == {
        'lts 2026.09 20261224.1798150949175',
        'stable 2026.10 20261225.2',
    }
    assert result['comparison']['conflicts'] == ['cadence', 'version', 'release']


def test_tgz_inspection_returns_deployment_package_provenance_without_runtime_namespace(tmp_path):
    path = write_asset(tmp_path)
    result = inspect_deployment_package(path)
    assert result['source'] == 'deployment_package'
    assert result['comparison']['status'] == 'observed_from_deployment_package'
    assert result['facts']['software.order_number']['value'] == 'ORDER9'
    assert result['facts']['software.order_number']['status'] == 'observed_from_deployment_package'
    assert result['facts']['software.version']['value'] == 'lts 2026.09 20261224.1798150949175'
    assert 'deployment.namespace' not in result['facts']
    assert 'Contour' not in str(result)
    assert 'license' not in str(result).lower()


def test_zip_wrapper_is_supported_without_reading_other_members(tmp_path):
    asset = asset_bytes()
    path = tmp_path / 'project.zip'
    with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
        archive.writestr('project/deploy/dac/' + ASSET_NAME, asset)
        archive.writestr('project/deploy/dac/private-material.bin', b'IGNORED_BYTES')
    result = inspect_deployment_package(path)
    assert result['asset']['path'].endswith(ASSET_NAME)
    assert 'IGNORED_BYTES' not in str(result)
