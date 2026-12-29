import pytest

from app.platforms import CollectionScopeError
from app.platforms.sas94.evidence import _blank_bundle, consolidate


def deferred_bundle():
    bundle = _blank_bundle(None, '', allow_missing_client=True)
    bundle['report_identity_pending'] = True
    return bundle


def identified_bundle(client='Portal customer', environment='Staging'):
    return _blank_bundle(client, environment)


def test_multiple_deferred_packages_consolidate_without_identity_scope_error():
    result = consolidate([deferred_bundle(), deferred_bundle()])
    assert result['report_identity_pending'] is True
    assert result['client'] is None
    assert result['environment'] == ''


def test_deferred_package_can_mix_with_portal_identified_package():
    result = consolidate([deferred_bundle(), identified_bundle()])
    assert result['client'] == 'Portal customer'
    assert result['environment'] == 'Staging'
    assert 'report_identity_pending' not in result


def test_conflicting_non_empty_environments_still_fail():
    with pytest.raises(CollectionScopeError):
        consolidate([identified_bundle(environment='Production'), identified_bundle(environment='Test')])
