import json

from app.platforms.viya4.deployment import ark_data


def test_ark_data_accepts_supported_report_above_legacy_limit(tmp_path):
    path = tmp_path / 'viya_deployment_report_data_large.json'
    payload = {
        '_gathered': '2026-12-27T12:27:10Z',
        'kubernetes': {'namespace': 'dac', 'versions': {}, 'nodes': {}},
        'padding': 'x' * (26 * 1024 * 1024),
    }
    path.write_text(json.dumps(payload), encoding='utf-8')
    assert ark_data(path)['namespace'] == 'dac'
