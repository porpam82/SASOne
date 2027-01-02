from app.web.routes import _detail_notices


def test_ready_readiness_notice_uses_persisted_coverage_only():
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}],
           'extracted': {'_web_coverage': {'fields': [
               {'field': 'confirmed', 'status': 'confirmed'},
               {'field': 'needs-review', 'status': 'review'},
           ]}}}
    notices = _detail_notices(job, 'en')
    assert notices['readiness'] == {'confirmed': 1, 'pending': 1, 'fields': ['Needs-review']}


def test_stale_collector_and_missing_server_notices_are_non_blocking(monkeypatch):
    monkeypatch.setattr('app.collector_download.package', lambda: ('SAS94_Collector_v5.2.71.tar.gz', b'', ''))
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}], 'extracted': {
        'hosts': [{'hostname': 'metadata.example.test'}, {'hostname': 'compute.example.test'}],
        'collection_packages': [{'hostname': 'metadata.example.test', 'collector_version': '5.2.67'}],
        '_web_coverage': {'fields': []},
    }}
    notices = _detail_notices(job, 'pt')
    assert notices['stale_collector']['current'] == '5.2.71'
    assert notices['stale_collector']['versions'] == ['5.2.67']
    assert notices['missing_hosts'] == ['compute.example.test']


def test_missing_hosts_matches_short_name_to_fqdn(monkeypatch):
    monkeypatch.setattr('app.collector_download.package', lambda: ('SAS94_Collector_v5.2.71.tar.gz', b'', ''))
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}], 'extracted': {
        'hosts': [{'hostname': 'sasserver01', 'fqdn': 'sasserver01.engage.sas.com'}],
        'collection_packages': [{'collection_host': 'sasserver01.engage.sas.com'}],
    }}
    assert _detail_notices(job, 'en')['missing_hosts'] == []


def test_missing_hosts_matches_uploaded_short_hostname(monkeypatch):
    monkeypatch.setattr('app.collector_download.package', lambda: ('SAS94_Collector_v5.2.71.tar.gz', b'', ''))
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}], 'extracted': {
        'hosts': [{'hostname': 'sasserver01', 'fqdn': 'sasserver01.engage.sas.com'}],
        'collection_packages': [{'hostname': 'sasserver01'}],
    }}
    assert _detail_notices(job, 'en')['missing_hosts'] == []


def test_safe_value_preserves_non_string_keys_as_strings():
    from app.platforms.sas94.parsers import safe_value
    assert safe_value({1: 'ok', 'password': 'secret'}) == {'1': 'ok'}


def test_legacy_bundle_without_collection_host_metadata_has_no_missing_claim(monkeypatch):
    monkeypatch.setattr('app.collector_download.package', lambda: ('SAS94_Collector_v5.2.71.tar.gz', b'', ''))
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}], 'extracted': {
        'hosts': [{'hostname': 'legacy-host'}], 'collection_packages': [], 'sources': []}}
    assert _detail_notices(job, 'en')['missing_hosts'] == []


def test_viya_without_web_coverage_does_not_render_zero_readiness():
    job = {'platform': 'viya4', 'state': 'ready', 'versions': [{'number': 1}],
           'extracted': {'summary': {'namespace': 'viya-test'}}}
    notices = _detail_notices(job, 'en')
    assert notices['readiness'] is None
