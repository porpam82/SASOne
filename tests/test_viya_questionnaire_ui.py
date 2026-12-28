"""Questionnaire control metadata and validation for the Viya portal."""

import pytest
from lxml import html
from fastapi.testclient import TestClient

from app.platform_service import field_groups, validate_web_answer
from app.platforms.viya4.fields import BY_KEY
from app.platforms.viya4.questionnaire import merge_answers
from app.main import app
from .support import authenticate, csrf, package_bytes, wait_ready


def _job(*, answers=None, facts=None):
    return {
        'platform': 'viya4',
        'answers': answers or {},
        'extracted': {'facts': facts or {}},
    }


def test_schema_exposes_control_types_and_known_choices():
    assert BY_KEY['cluster.infrastructure_as_code'].input_type == 'boolean'
    assert BY_KEY['engagement.start_date'].input_type == 'date'
    assert BY_KEY['identity.ldap.type'].input_type == 'select'
    assert BY_KEY['identity.ldap.host'].input_type == 'hostname'
    assert BY_KEY['software.products'].input_type == 'multiselect'
    groups, _, _ = field_groups(_job())
    records = {item['field']['key']: item['field'] for items in groups.values() for item in items}
    assert records['cluster.infrastructure_as_code']['choices'] == ['Yes', 'No']
    assert records['identity.ldap.type']['choices']
    assert records['deployment.operator_used']['input_type'] == 'select'
    assert records['urls.studio']['input_type'] == 'url'
    assert records['cluster.availability_zone_scope']['input_type'] == 'number'
    assert records['customer.name']['required'] is True
    assert records['document.author']['required'] is False


def test_products_use_source_derived_multiselect_options_only():
    facts = {'software.products': {'value': 'SAS Visual Analytics\nSAS Studio', 'source': 'license metadata'}}
    groups, _, _ = field_groups(_job(facts=facts))
    assert not any(item['field']['key'] == 'software.products'
                   for items in groups.values() for item in items)


def test_review_value_remains_an_editable_portal_question():
    groups, _, _ = field_groups(_job(facts={
        'identity.provider': {'value': 'LDAP', 'status': 'review', 'source': 'runtime and package'},
    }))
    item = next(item for items in groups.values() for item in items
                if item['field']['key'] == 'identity.provider')
    assert item['field']['readonly'] is False
    assert item['record']['status'] == 'review'


def test_persisted_processing_gap_list_is_the_portal_question_set():
    job = _job(facts={
        'customer.name': {'value': 'Observed Customer', 'status': 'observed'},
        'identity.provider': {'value': 'LDAP', 'status': 'missing'},
    })
    job['extracted']['questionnaire_gaps'] = [
        {'key': 'identity.provider', 'status': 'missing'},
    ]
    groups, _, _ = field_groups(job)
    keys = {item['field']['key'] for items in groups.values() for item in items}
    assert keys == {'identity.provider'}


def test_iac_owner_is_hidden_until_iac_is_yes():
    groups, _, _ = field_groups(_job(answers={'cluster.infrastructure_as_code': {'value': 'No'}}))
    owner = next(item['field'] for items in groups.values() for item in items
                 if item['field']['key'] == 'cluster.infrastructure_as_code_owner')
    assert owner['depends_visible'] is False
    groups, _, _ = field_groups(_job(answers={'cluster.infrastructure_as_code': {'value': 'Yes'}}))
    owner = next(item['field'] for items in groups.values() for item in items
                 if item['field']['key'] == 'cluster.infrastructure_as_code_owner')
    assert owner['depends_visible'] is True


@pytest.mark.parametrize(('key', 'value'), [
    ('urls.studio', 'https://studio.example.test'),
    ('identity.ldap.host', 'ldap.example.test'),
    ('engagement.start_date', '2026-12-27'),
    ('cluster.availability_zone_scope', '3'),
])
def test_valid_controls_are_accepted(key, value):
    validate_web_answer('viya4', key, value, '')


@pytest.mark.parametrize(('key', 'value'), [
    ('urls.studio', 'not-a-url'),
    ('identity.ldap.host', 'not a hostname'),
    ('engagement.start_date', '2026-02-31'),
    ('cluster.availability_zone_scope', '-1'),
])
def test_invalid_controls_have_validation_errors(key, value):
    with pytest.raises(ValueError):
        validate_web_answer('viya4', key, value, '')


def test_datetime_is_validated_as_iso(monkeypatch):
    from app.questionnaire import Field
    monkeypatch.setitem(BY_KEY, 'test.datetime', Field('test.datetime', 'Test datetime', 'Test', input_type='datetime'))
    validate_web_answer('viya4', 'test.datetime', '2026-12-27T13:45', '')
    with pytest.raises(ValueError):
        validate_web_answer('viya4', 'test.datetime', '27/12/2026 13:45', '')


def test_answers_are_preserved_when_questionnaire_is_reopened():
    existing = {'engagement.start_date': {'value': '2026-12-27', 'note': 'confirmed'}}
    merged = merge_answers(existing, {'identity.ldap.type': {'value': 'OpenLDAP'}})
    assert merged['engagement.start_date']['value'] == '2026-12-27'
    assert merged['identity.ldap.type']['value'] == 'OpenLDAP'


def test_detail_renders_native_controls_and_hides_evidenced_questions(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'name': 'UI controls'},
                               files={'archive': ('fixture.tgz', package_bytes())})
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        document = html.fromstring(client.get(f'/installations/{ident}').text)
        assert document.xpath('//select[@name="cluster.infrastructure_as_code"]')
        assert document.xpath('//input[@type="date"]')
        assert document.xpath('//input[@type="url"]')
        # A collected zone value is read-only. The descriptor still selects a
        # numeric control whenever that field is unanswered.
        groups, _, _ = field_groups(_job())
        assert any(item['field']['input_type'] == 'number'
                   for items in groups.values() for item in items
                   if item['field']['key'] == 'cluster.availability_zone_scope')
        # A collected value is displayed read-only and has no answer control.
        if document.xpath('//textarea[@readonly]'):
            assert not document.xpath('//textarea[@readonly][@name]')


def test_detail_shows_persisted_gap_questions_as_visible_list(isolated_data):
    with TestClient(app) as client:
        authenticate(client)
        token = csrf(client.get('/'))
        response = client.post('/installations', data={'csrf': token, 'name': 'Visible gap questions'},
                               files={'archive': ('fixture.tgz', package_bytes())})
        ident = str(response.url).split('/')[-1]
        wait_ready(client, ident)
        document = html.fromstring(client.get(f'/installations/{ident}').text)
        assert document.xpath('//h2[@id="viya-questions-title"]')
        assert document.xpath('//details[@data-field-group][@open]')
