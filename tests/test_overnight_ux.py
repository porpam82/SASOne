from app.web.routes import _detail_notices


def test_ready_readiness_notice_uses_persisted_coverage_only():
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}],
           'extracted': {'_web_coverage': {'fields': [
               {'field': 'confirmed', 'status': 'confirmed'},
               {'field': 'needs-review', 'status': 'review'},
           ]}}}
    notices = _detail_notices(job, 'en')
    assert notices['readiness'] == {'confirmed': 1, 'pending': 1, 'fields': ['needs-review']}


def test_stale_collector_and_missing_server_notices_are_non_blocking(monkeypatch):
    monkeypatch.setattr('app.collector_download.package', lambda: ('SAS94_Collector_v5.2.68.tar.gz', b'', ''))
    job = {'platform': 'sas94', 'state': 'ready', 'versions': [{'number': 1}], 'extracted': {
        'hosts': [{'hostname': 'metadata.example.test'}, {'hostname': 'compute.example.test'}],
        'collection_packages': [{'hostname': 'metadata.example.test', 'collector_version': '5.2.67'}],
        '_web_coverage': {'fields': []},
    }}
    notices = _detail_notices(job, 'pt')
    assert notices['stale_collector']['current'] == '5.2.68'
    assert notices['stale_collector']['versions'] == ['5.2.67']
    assert notices['missing_hosts'] == ['compute.example.test']
