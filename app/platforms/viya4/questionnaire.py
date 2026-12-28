"""Viya field policy and compatibility for the incremental Excel format."""
from .fields import QUESTIONNAIRE_FIELDS, BY_KEY, ENGLISH, CHOICES, PORTAL_EXCLUDED_KEYS
from .template_fields import personnel_template
from ...questionnaire import QuestionnaireSchema, WorkbookAnswers
from ...questionnaire import merge_answers as _merge_answers
from ...documents.xlsx import add_choices, has_value, UNKNOWN
from ...documents import xlsx

SHEETS = {
    'Installation': ['Instalação'],
    'Issues and support': ['Incidentes e suporte'],
    'Configuration': ['Cluster','Armazenamento','Identidade','LDAP','Segurança','URLs','Deployment'],
}

TABLE_FIELDS = {'engagement.customer_personnel','engagement.sas_personnel','engagement.support_cases','document.distribution'}

MISSING_FORMAT = 'viya-missing-fields-v1'

SCHEMA = QuestionnaireSchema(
    fields=QUESTIONNAIRE_FIELDS,
    labels=ENGLISH,
    choices=CHOICES,
    sheets=SHEETS,
    table_fields=frozenset(TABLE_FIELDS),
    format_id=MISSING_FORMAT,
    title='SAS Viya installation report questionnaire',
    source_only_fields=frozenset({'deployment.directory'}),
    whole_number_fields=frozenset({'cluster.availability_zone_scope'}),
    legacy_fields=frozenset({'deployment.internal_accounts'}),
    preserved_response_keys={'SAS Viya Internal Accounts': 'deployment.internal_accounts'},
)


def translate_response(value):
    return {'sim': 'Yes', 'não': 'No', 'nao': 'No', 'dedicado': 'Dedicated',
            'partilhado': 'Shared', 'non-dedicated': 'Shared', 'não sei': "I don't know", 'nao sei': "I don't know",
            'não aplicável': 'Not applicable', 'nao aplicavel': 'Not applicable',
            'n/a': 'Not applicable'}.get(value.strip().casefold(), value)


def needs_information(key, answers, resolved):
    field = BY_KEY.get(key)
    if field and field.depends_on:
        dependency, expected = field.depends_on
        dependency_record = resolved.get(dependency, {})
        dependency_answer = answers.get(dependency, {})
        dependency_value = dependency_answer.get('value', '') if isinstance(dependency_answer, dict) else dependency_answer
        dependency_value = dependency_value or dependency_record.get('value', '')
        if str(dependency_value).strip().casefold() != expected.casefold():
            return False
    return xlsx.needs_information(key, answers, resolved, schema=SCHEMA)


def visible_fields(answers, resolved):
    return tuple(field for field in QUESTIONNAIRE_FIELDS
                 if not field.depends_on or needs_information(field.key, answers, resolved)
                 or (field.depends_on[0] in answers and
                     str((answers[field.depends_on[0]].get('value', '') if isinstance(answers[field.depends_on[0]], dict)
                          else answers[field.depends_on[0]])).strip().casefold() == field.depends_on[1].casefold()))


def export_workbook(answers=None, resolved=None):
    return xlsx.export_workbook(answers, resolved, schema=SCHEMA, personnel_template=personnel_template)


def import_workbook(data):
    return xlsx.import_workbook(data, schema=SCHEMA)


def merge_answers(existing, incoming):
    merged = _merge_answers(existing, incoming, table_fields=SCHEMA.table_fields)
    for key in list(merged):
        if key in PORTAL_EXCLUDED_KEYS:
            del merged[key]
    return merged
