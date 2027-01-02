"""Public comparison fields from immutable publications. Never render evidence records."""

from collections import defaultdict
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit

from .json_storage import read_json_artifact
from .redaction import redact

# Stable field identities, shared across storage versions and both platforms.
FIELDS = {
    'deployment.environment': 'environment',
    'deployment.namespace': 'namespace',
    'deployment.topology': 'topology',
    'software.version': 'release',
    'software.order_number': 'order',
    'software.products': 'products',
    'software.deployed_components': 'components',
    'identity.authentication_methods': 'authentication',
    'security.tls_mode': 'tls',
    'cluster.tenancy': 'tenancy',
    'cluster.infrastructure_as_code': 'iac',
    'deployment.application_exposure': 'exposure',
    'deployment.server': 'hosts',
    'servers[].summary.sas_release': 'release',
    'servers[].summary.machine_name': 'hosts',
    'servers[].summary.web_authentication_provider': 'authentication',
    'servers[].summary.sas_order_numbers': 'order',
    'licenses[].products': 'products',
    'servers[].installed_products.item.name': 'products',
    'servers[].summary.operating_system': 'infrastructure',
    'servers[].summary.memory_ram': 'memory',
    'servers[].summary.cpu_count': 'cpu',
    'servers[].hotfixes.item.hotfix_numbers': 'hotfixes',
    'servers[].ports.item.port_number': 'ports',
    'product_urls[].url': 'urls',
}
GROUPS = {
    'deployment': ('platform', 'release', 'environment', 'namespace', 'topology'),
    'infrastructure': ('hosts', 'nodes', 'infrastructure', 'cpu', 'memory', 'tenancy', 'iac'),
    'licences': ('order', 'products', 'expiry'),
    'software': ('hotfixes', 'components'),
    'network': ('ports', 'urls', 'authentication', 'tls', 'exposure'),
}
SAFE = re.compile(r"[\w .+,&()/:_-]{1,250}\Z")
ACCEPTED = {
    'confirmed',
    'observed',
    'configured',
    'provided',
    'derived',
    'recorded',
    'validated',
    'manual',
    'collected',
    'ok',
}


def value_of(record):
    return record.get('value') if isinstance(record, dict) else record


def clean(value, field):
    if not isinstance(value, (str, int)) or isinstance(value, bool):
        return ''
    text = str(value).strip()
    if (
        not text
        or len(text) > 512
        or redact(text) != text
        or re.search(r'-----|\{sas00|\beyJ[\w-]+\.|\[REDACTED\]|://[^/]*@', text, re.I)
    ):
        return ''
    if field == 'urls':
        try:
            url = urlsplit(text)
            if (
                url.scheme not in ('http', 'https')
                or not url.hostname
                or url.username
                or url.password
                or not SAFE.fullmatch(url.path or '/')
            ):
                return ''
            return (
                urlunsplit((url.scheme, url.netloc, url.path, '', ''))
                if re.fullmatch(r'[A-Za-z0-9.\[\]:_-]+', url.netloc)
                else ''
            )
        except ValueError:
            return ''
    return text if SAFE.fullmatch(text) else ''


def snapshot(provenance, manifest):
    platform = provenance.get('platform') or manifest.get('platform')
    extracted = provenance.get('extracted') or {}
    fields = defaultdict(set)

    def add(key, record, host=''):
        value = value_of(record)
        if isinstance(value, str):
            values = value.splitlines() if key in ('products', 'components', 'hotfixes', 'urls') else [value]
        elif isinstance(value, list):
            values = value
        else:
            values = [value]
        for item in values:
            text = clean(item, key)
            if text:
                fields[key].add(host + ' · ' + text if host else text)

    add('platform', {'viya4': 'SAS Viya 4', 'sas94': 'SAS 9.4'}.get(platform))
    coverage = (extracted.get('_web_coverage') or {}).get('fields', [])
    facts = extracted.get('facts') or {}
    if isinstance(facts, dict):
        for key, rec in facts.items():
            dest = 'urls' if key.startswith('urls.') else FIELDS.get(key)
            if dest:
                add(dest, rec)
    for row in coverage:
        key = row.get('normalized_field') or row.get('field', '')
        dest = FIELDS.get(key)
        if key.startswith('licenses[].') and key.rsplit('.', 1)[-1] in (
            'expiry_date',
            'expiration_date',
            'expiry',
            'expiration',
        ):
            dest = 'expiry'
        if key.startswith(('licenses[].', 'servers[].installed_products.')) and key.endswith(
            ('.product', '.product_name', '.software_component')
        ):
            dest = 'products'
        if dest and row.get('status') in ACCEPTED:
            add(
                dest,
                row,
                (
                    clean(row.get('host'), 'hosts')
                    if dest in ('ports', 'hotfixes', 'authentication', 'release')
                    else ''
                ),
            )
    for node in extracted.get('nodes', []):
        add('nodes', node.get('name'))
    for host in extracted.get('hosts', []):
        if isinstance(host, dict):
            add('hosts', host.get('hostname'))
    for key in ('namespace', 'platform', 'kubernetes'):
        add(
            'namespace' if key == 'namespace' else 'infrastructure', (extracted.get('summary') or {}).get(key)
        )
    add('environment', extracted.get('environment'))
    add('topology', (extracted.get('_web_architecture') or {}).get('deployment'))
    for key in ('environment', 'topology'):
        add(key, provenance.get(key))
    # Operator values are projected only for named technical fields. Free-text
    # notes, LDAP identities, installation keys and restricted lines stay out.
    answers = provenance.get('answers') or {}
    for key, dest in FIELDS.items():
        if key in answers:
            add('answer_' + dest, answers[key])
    pending = manifest.get('unresolved')
    confirmed = sum(r.get('status') in ACCEPTED for r in coverage) if coverage else None
    if platform == 'viya4' and isinstance(facts, dict) and extracted:
        from .platforms.viya4.resolution import resolve

        confirmed = sum(r.get('status') in ACCEPTED for r in resolve(extracted, answers).values())
    return {
        'fields': {key: sorted(values) for key, values in fields.items()},
        'pending': pending if type(pending) is int else None,
        'confirmed': confirmed,
    }


def load_snapshot(directory, version, platform):
    # Early versions stored vN.docx side by side under reports/. A generic
    # provenance file in that shared directory cannot identify a version.
    dedicated = len(Path(version.get('filename', 'version/report.docx')).parts) > 1
    if dedicated:
        try:
            return read_json_artifact(directory / 'version-snapshot.json')
        except FileNotFoundError:
            pass
    provenance = {}
    legacy = f"v{version['number']}-provenance.json"
    for name in ('provenance.json', legacy) if dedicated else (legacy,):
        try:
            provenance = read_json_artifact(directory / name)
            break
        except FileNotFoundError:
            continue
    if 'answers' not in provenance:
        legacy_answers = version.get('answers') or {}
        if isinstance(legacy_answers, str):
            try:
                legacy_answers = json.loads(legacy_answers)
            except ValueError:
                legacy_answers = {}
        if isinstance(legacy_answers, dict):
            provenance['answers'] = legacy_answers
    return snapshot(
        {'platform': platform, **provenance},
        {'unresolved': version.get('unresolved'), **(version.get('manifest') or {})},
    )


def compare(base, target):
    groups = {}
    totals = dict.fromkeys(('added', 'removed', 'changed', 'unchanged'), 0)
    for group, keys in [
        *GROUPS.items(),
        ('answers', tuple('answer_' + k for k in sorted(set(FIELDS.values())))),
    ]:
        rows = []
        for key in keys:
            old = base['fields'].get(key, [])
            new = target['fields'].get(key, [])
            if not old and not new:
                continue
            status = (
                'unchanged' if old == new else 'added' if not old else 'removed' if not new else 'changed'
            )
            totals[status] += 1
            rows.append({'key': key.removeprefix('answer_'), 'old': old, 'new': new, 'status': status})
        if rows:
            groups[group] = rows
    return groups, totals
