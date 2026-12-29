"""Explicit web adapters over the existing platform engines.

Uploaded originals are immutable. A job receives an exact source/answer snapshot;
the web layer never invokes a workbook to complete either platform's report.
"""
from copy import deepcopy
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from .questionnaire import Field

PLATFORMS = {'viya4': 'SAS Viya 4', 'sas94': 'SAS 9.4 Linux'}
TOPOLOGIES = {'multi-machine': 'Multi-Machine (tiers por confirmar)', 'single': 'Single Machine', 'multi-tier': 'Multi-Tier'}
TOPOLOGIES.update({key + '-grid': label + ' + Grid' for key, label in TOPOLOGIES.items()})
TOPOLOGIES['grid'] = 'Grid'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def contained(root, relative):
    root = Path(root).resolve()
    candidate = (root / relative).resolve()
    if not candidate.is_relative_to(root) or candidate == root:
        raise ValueError('O caminho do ficheiro não pertence à instalação.')
    return candidate


def source_records(job):
    return [deepcopy(row) for row in job.get('collections', []) if row.get('active', True)]


def _sas_identities(bundles):
    """Compatibility entry over the shared consolidation identity contract."""
    from .platforms.sas94.evidence import validate_consolidation_identities
    validate_consolidation_identities(bundles)


def extract_installation(job, folder):
    platform = job.get('platform', 'viya4')
    records = source_records(job)
    migrated_project = None
    if platform == 'viya4':
        # Older portal submissions could store project.zip in collections when
        # the browser rejected the separate project control. Treat that saved
        # file as supplemental evidence on the next generation.
        for row in records:
            if Path(row.get('name', '')).stem.casefold() == 'project':
                migrated_project = row
                break
        if migrated_project:
            records = [row for row in records if row is not migrated_project]
    paths = []
    for row in records:
        path = contained(Path(folder) / 'input', row['stored'])
        if not path.is_file() or (row.get('sha256') and digest(path) != row['sha256']):
            raise ValueError('A integridade de uma recolha não corresponde ao registo guardado.')
        paths.append(path)
    if platform == 'viya4':
        from .platforms.viya4.collector import extract_collections
        from .workflows import prepare_deployment, _merge_deployment_facts
        # Earlier Viya collections remain immutable in source/report history.
        expanded = []
        scratch = (Path(folder) / 'attempts' / (job.get('job_token') or 'viya-zip-input'))
        for path in paths:
            if path.suffix.lower() != '.zip':
                expanded.append(path)
                continue
            scratch.mkdir(parents=True, exist_ok=True, mode=0o700)
            with ZipFile(path) as archive:
                members = [info for info in archive.infolist()
                           if not info.is_dir() and info.filename.lower().endswith(('.tgz', '.tar.gz'))
                           and '.sanitized.' not in Path(info.filename).name.lower()]
                if len(members) != 1:
                    raise ValueError('A Viya collection ZIP must contain exactly one TGZ/TAR.GZ collection.')
                target = scratch / Path(members[0].filename).name
                target.write_bytes(archive.read(members[0]))
                target.chmod(0o600)
                expanded.append(target)
                # The authorised dac-disco ZIP may also carry the paired ARK
                # report and JSON. Keep them in the same private scratch area
                # so the normal deployment compiler embeds the original HTML.
                for suffix in ('.html', '.json'):
                    candidates = [i for i in archive.infolist()
                                  if not i.is_dir() and i.filename.lower().endswith(suffix)]
                    if len(candidates) == 1:
                        child = scratch / Path(candidates[0].filename).name
                        child.write_bytes(archive.read(candidates[0]))
                        child.chmod(0o600)
                        if suffix == '.html':
                            zip_report = child
                        else:
                            zip_data = child
        if expanded:
            extracted = extract_collections(expanded)
        else:
            from .workflows import empty_viya_extraction
            extracted = empty_viya_extraction()
            extracted['summary']['runtime_status'] = 'missing'
            extracted['warnings'].append('No ARK runtime collection was supplied. Runtime fields require review.')
        attachments = deepcopy(job.get('attachments', {}))
        if migrated_project and 'project_zip' not in attachments:
            attachments['project_zip'] = {
                'stored': migrated_project['stored'], 'name': migrated_project['name'],
                'size': migrated_project['size'], 'sha256': migrated_project.get('sha256'),
                'uploaded_at': migrated_project.get('uploaded_at'),
            }
        for attachment in attachments.values():
            path = contained(Path(folder) / 'input', attachment['stored'])
            if not path.is_file() or (attachment.get('sha256') and digest(path) != attachment['sha256']):
                raise ValueError('A integridade de um complemento não corresponde ao registo guardado.')
        report, data = attachments.get('deployment'), attachments.get('deployment_data')
        if report is None and 'zip_report' in locals():
            report = {'stored': str(zip_report.relative_to(Path(folder) / 'input')) if zip_report.is_relative_to(Path(folder) / 'input') else str(zip_report), 'name': zip_report.name}
        if data is None and 'zip_data' in locals():
            data = {'stored': str(zip_data.relative_to(Path(folder) / 'input')) if zip_data.is_relative_to(Path(folder) / 'input') else str(zip_data), 'name': zip_data.name}
        prepare_deployment(extracted,
            report=Path(report['stored']) if report and Path(report['stored']).is_absolute() else contained(Path(folder) / 'input', report['stored']) if report else None,
            data=Path(data['stored']) if data and Path(data['stored']).is_absolute() else contained(Path(folder) / 'input', data['stored']) if data else None,
            report_name=report['name'] if report else None,
            data_name=data['name'] if data else None)
        from .platforms.viya4.web_sources import apply_web_sources
        supplements = [{'kind': kind, 'path': contained(Path(folder)/'input', row['stored']),
                        'name': row['name']} for kind, row in attachments.items()
                       if kind in {'project_zip','license','procsetinit'}]
        extracted = apply_web_sources(extracted, supplements, job.get('answers'),
            selected_project=attachments.get('project_zip', {}).get('selected_project'),
            installation_customer=None if automatic_catalogue(job) else job.get('customer'))
        # Keep ARK facts primary while retaining safe deployment-package metadata
        # as corroboration or review alternatives. The package never supplies a
        # runtime namespace or an active Contour claim.
        project = attachments.get('project_zip')
        if project:
            from .platforms.viya4.source_facts import inspect_deployment_package
            package_path = contained(Path(folder) / 'input', project['stored'])
            try:
                package = inspect_deployment_package(package_path)
            except (ValueError, OSError):
                package = None
            if package:
                _merge_deployment_facts(extracted, package)
        return extracted
    if platform != 'sas94' or not paths:
        raise ValueError('Selecione uma plataforma suportada e pelo menos uma recolha.')
    from .platforms.sas94.processing import load_collections
    # Keep temporary 7Z expansion inside the worker's existing disk budget.
    attempt = contained(Path(folder) / 'attempts', job['job_token']) if job.get('job_token') else None
    bundle = load_collections(paths, temp_parent=attempt)
    # Attach a validated, deterministic comparison record to report
    # provenance. Unsupported upload formats remain valid evidence and carry
    # an explicit non-comparable status.
    from .platforms.sas94.processing import baseline_comparison
    bundle['_baseline_comparison'] = baseline_comparison(paths)
    # Operator labels organize the web catalogue; they must not override
    # contradictory source customer/environment identities.
    if automatic_catalogue(job):
        return bundle
    if bundle.get('report_identity_pending'):
        portal_client = str(job.get('customer') or job.get('answers', {}).get('customer.name', {}).get('value', '')).strip()
        portal_environment = str(job.get('environment') or job.get('answers', {}).get('deployment.environment', {}).get('value', '')).strip()
        if portal_client and portal_environment:
            from .platforms.sas94.evidence import add_manual_answers
            bundle['client'], bundle['environment'] = portal_client, portal_environment
            bundle = add_manual_answers(bundle, {
                'identity.client': {'value': portal_client},
                'identity.environment': {'value': portal_environment},
            }, actor='Portal questionnaire')
            bundle['report_identity_pending'] = False
    for field, source_field in [('customer', 'client'), ('environment', 'environment')]:
        expected, observed = str(job.get(field, '')).strip(), str(bundle.get(source_field) or '').strip()
        # Deferred collector packages intentionally leave report identity to
        # the portal. The supplied answers establish that identity and must
        # not be treated as a source conflict. Non-empty captured identities
        # still follow the strict mismatch check below.
        if bundle.get('report_identity_pending') and source_field in {'client', 'environment'}:
            continue
        if expected and observed and expected.casefold() != observed.casefold():
            raise ValueError('A identificação de cliente/ambiente não coincide com as recolhas. '
                             'Confirme o conjunto antes de gerar documentação.')
    return bundle


def automatic_catalogue(job):
    versions = job.get('versions') or []
    if versions and versions[0].get('manifest', {}).get('automatic_catalogue'):
        return True
    return not any(job.get(key) for key in ('customer', 'environment', 'topology'))


def catalogue_labels(platform, extracted, answers):
    if platform == 'viya4':
        from .platforms.viya4.resolution import resolve
        from .platforms.viya4.fields import FIELDS, WEB_CONTEXT_FIELDS
        fields = resolve(extracted, answers, fields=[*FIELDS, *WEB_CONTEXT_FIELDS])
        return (fields['customer.name']['value'], fields['deployment.environment']['value'], '')
    from .platforms.sas94.report import ACCEPTED
    fields = {}
    for record in extracted.get('_web_coverage', {}).get('fields', []):
        if record.get('field') in {'customer.name', 'deployment.environment'}:
            fields.setdefault(record['field'], record)
    architecture = extracted.get('_web_architecture', {})
    deployment = architecture.get('deployment', {})
    topology = ''
    deployment_type = deployment.get('value') if deployment.get('status') in ACCEPTED else None
    roles_by_host = [{role['value'] for role in host.get('roles', [])
                      if role.get('value') and role.get('status') in ACCEPTED and role.get('sources')}
                     for host in architecture.get('hosts', [])]
    if deployment.get('status') != 'conflict':
        if deployment_type == 'Single Machine Deployment':
            topology = 'single'
        elif deployment_type == 'Multi-Machine Deployment':
            tier_roles = [{'Metadata'}, {'Compute', 'Workspace', 'Stored Process', 'Object Spawner'},
                          {'Midtier', 'Web'}]
            tier_hosts = [{i for i, roles in enumerate(roles_by_host) if roles & tier}
                          for tier in tier_roles]
            distributed = any(a and b and len(a | b) > 1 for i, a in enumerate(tier_hosts)
                              for b in tier_hosts[i + 1:])
            topology = 'multi-tier' if distributed else 'multi-machine'
        if any(role.startswith('Grid') for roles in roles_by_host for role in roles):
            topology = topology + '-grid' if topology else 'grid'
        if not deployment_type and architecture.get('hosts'):
            host_count = len(architecture.get('hosts', []))
            if host_count == 1 and any('Single Machine' in role for roles in roles_by_host for role in roles):
                topology = 'single'
            elif host_count > 1:
                tier_roles = [{'Metadata'}, {'Compute', 'Workspace', 'Stored Process', 'Object Spawner'},
                              {'Midtier', 'Web'}]
                tier_hosts = [{i for i, roles in enumerate(roles_by_host) if roles & tier}
                              for tier in tier_roles]
                topology = 'multi-tier' if any(a and b and len(a | b) > 1
                                              for i, a in enumerate(tier_hosts)
                                              for b in tier_hosts[i + 1:]) else 'multi-machine'
                if any(role.startswith('Grid') for roles in roles_by_host for role in roles):
                    topology += '-grid'

    def label(key):
        record = fields.get(key, {})
        return (record.get('value') or '') if record.get('status') in ACCEPTED else ''
    return label('customer.name'), label('deployment.environment'), topology


def _as_text(value):
    if value is None:
        return ''
    return json.dumps(value, ensure_ascii=False) if isinstance(value, (dict, list)) else str(value)



def _evidence_status(record):
    """Translate native provenance classes without claiming live operation."""
    if record.get('status') in {'conflict','missing','not_found','partial','review','unresolved'}:
        return record['status']
    classes = set(record.get('evidence_classes', []))
    if record.get('evidence_state'):
        return record['evidence_state']
    if classes & {'operator_assertion','manual_user','document_control'} or record.get('method') == 'manual':
        return 'provided'
    if classes and classes <= {'live_system','supplied_linux_capture'}:
        return 'observed'
    return 'configured' if classes else 'review'


def _source_hosts(bundle):
    """Read the saved native diagram mapping, never infer FQDNs or roles."""
    from .platforms.sas94.report import Resolver, ACCEPTED
    from .redaction import sanitize_value
    resolver = Resolver(bundle, {})
    mapped = bundle.get('_web_architecture', {}).get('hosts', [])
    result = []
    for raw in bundle.get('hosts', []):
        short = raw.get('hostname')
        matches = [host for host in mapped if any(resolver.same_host(short, alias)
                   for alias in host.get('aliases', []))]
        record = {'value':None,'status':'conflict' if len(matches)>1 else 'missing','sources':[]}
        roles = []
        if len(matches)==1:
            record = sanitize_value(deepcopy(matches[0].get('hostname') or record))
            roles = [sanitize_value(deepcopy(role)) for role in matches[0].get('roles', [])
                     if role.get('sources')]
        # A short name is a scoped identifier, not evidence of a complete FQDN.
        value = record.get('value')
        fqdn = value if (record.get('status') in ACCEPTED and record.get('sources')
                         and isinstance(value,str) and '.' in value) else None
        for role in roles:
            role['display_status'] = _evidence_status(role)
        result.append({**deepcopy(raw), 'fqdn':fqdn,
            'identity':record, 'identity_status':(_evidence_status(record)
                if fqdn or record.get('status')=='conflict' else 'missing'),
            'roles':[r['value'] for r in roles if r.get('value')], 'role_records':roles})
    return result


def _summary_conflict_candidates(bundle, row):
    """Enrich old saved coverage for display; never rewrite a report or answer."""
    from .redaction import sanitize_value
    candidates = row.get('candidates', [])
    normalized = row.get('normalized_field', '')
    if (not candidates and row.get('status')=='conflict' and row.get('host')
            and normalized.startswith('servers[].summary.')):
        from .platforms.sas94.report import Resolver
        # Use the native field resolver and its exact host/class filters, not
        # a global fact-key search or an arbitrary display-label association.
        observed = Resolver(bundle, {}).resolve(row['field'], {'host':row['host']})
        if observed.get('status')=='conflict':
            candidates = observed.get('candidates', [])
    candidates = sanitize_value(deepcopy(candidates))
    # SAS 9.4 records can contain plain alternatives or values with provenance.
    candidates = [item if isinstance(item, dict) else {'value': item} for item in candidates]
    for candidate in candidates:
        value = candidate.get('value')
        if (normalized=='servers[].summary.memory_ram'
                and isinstance(value,(int,float)) and not isinstance(value,bool)):
            candidate['raw_value'] = value
            candidate['value'] = f'{value/1024**3:g} GiB'
    return candidates


def _website_field(record):
    return {**record, 'field': 'identity.customer_website', 'label': 'Site oficial do cliente',
            'section': 'Instalação', 'required': False}


def _review_coverage(bundle, answers, rows):
    """Refresh stale gaps from the last publication without changing it or its answer keys."""
    from .platforms.sas94.installation_distribution import DistributionData
    from .platforms.sas94.key_configuration import ConfigurationData
    from .platforms.sas94.remaining_data import RemainingData
    from .platforms.sas94.remaining_sections import section_applicable
    from .platforms.sas94.report import Resolver

    resolver = distribution = configuration = remaining = None
    paths, applicable = {}, {}
    saved_keys = {row.get('answer_key') or row.get('field') for row in rows}
    hosts = {h.get('hostname') or h.get('fqdn') for h in bundle.get('hosts', [])}
    for row in rows:
        field = row.get('field') or ''
        key = row.get('answer_key') or field
        host = row.get('host')
        resource = field.rsplit('.', 1)[-1]
        local = host and host in hosts and field.startswith(f'servers[{host}].')
        installation = local and field == f'servers[{host}].installation.{resource}' and resource in {
            'plan_file', 'media_location', 'media_host', 'sid_file'}
        config = local and field.endswith('.configuration_files.item.path') and '@row:' in key
        section = ('webapps' if local and '.web_applications.' in field else
                   'va' if field.startswith('visual_analytics.') else None)
        if (row.get('status') not in {'missing', 'not_found'} or not (installation or config or section)
                or row.get('review_prompt') is False or not bundle.get('facts')):
            yield row
            continue
        if resolver is None:
            manual = {k:v for k,v in answers.items() if not isinstance(v, dict) or not v.get('scope_review_required')}
            resolver = Resolver(_manual_topology(bundle, manual), manual, index_facts=True)
        if installation:
            distribution = distribution or DistributionData(resolver)
            record = (distribution.host(host)['values']['media_host'] if resource == 'media_host'
                      else distribution.path(resource, host))
            if record.get('value') or record.get('status') == 'conflict':
                row = {**row, 'reason': record.get('derivation'), **record}
        elif config:
            configuration = configuration or ConfigurationData(resolver)
            if host not in paths:
                paths[host] = {}
                for _, group in configuration.groups(host):
                    for item in group:
                        product = item['product']
                        current = {**item['path'], 'answer_key': item['answer_key'], 'field': field,
                                   'section': '4 Key Configuration Files', 'host': host, 'required': True,
                                   'product_label': product, 'label': product + ' · ' + (item.get('required_file') or '')}
                        paths[host][item['answer_key']] = current
                        if item['answer_key'] not in saved_keys:
                            yield current
            if key in paths[host]:
                row = paths[host][key]
            elif key not in answers and (row.get('location') or '').startswith('key-configuration:'):
                # Replaced by the current component rows. Never pair by ordinal.
                continue
        else:
            remaining = remaining or RemainingData(resolver)
            if (section, host) not in applicable:
                cells = remaining.webapps(host) if section == 'webapps' else remaining.va()
                applicable[section, host] = section_applicable(section, remaining, host, cells)
            if not applicable[section, host] and key not in answers:
                continue
        yield row


def fields_and_records(job):
    """A complete editable catalogue, including already populated fields."""
    if job.get('platform', 'viya4') == 'viya4':
        from .platforms.viya4.fields import FIELDS, WEB_CONTEXT_FIELDS
        from .platforms.viya4.collector import resolve
        fields = [*FIELDS, *WEB_CONTEXT_FIELDS]
        answers = job.get('answers') or {}
        resolved = resolve(job.get('extracted'), answers, fields=fields)
        # Keep dependent fields in the catalogue so the browser can reveal them
        # immediately when the controlling answer changes. The descriptor marks
        # them hidden for the current state, while the workbook export omits
        # them until their dependency is satisfied.
        return fields, {field.key: resolved[field.key] for field in fields}
    extracted = job.get('extracted') or {}
    coverage = extracted.get('_web_coverage', {})
    fields, records = [], {}
    from .platforms.sas94.architecture import ROLE_NAMES
    bundle = job.get('extracted') or {}
    display_hosts = _source_hosts(bundle)
    for host in display_hosts:
        hostname = host['hostname']
        display = host.get('fqdn') or hostname
        key = 'architecture.roles@' + hostname
        observations = [f for f in bundle.get('facts', []) if f.get('scope', {}).get('host') == hostname
                        and f.get('key') in {'collection.roles','identity.roles','system.roles','infrastructure.roles'}]
        labels = list(dict.fromkeys(ROLE_NAMES.get(str(role), str(role)) for row in observations
            for role in (row['value'] if isinstance(row.get('value'),list) else [row.get('value')]) if role))
        fields.append(Field(key, 'Funções — ' + display, 'Arquitetura e funções',
            'Separe por vírgula: Metadata, Compute, Grid Control, Grid Node, Midtier, Shared infrastructure. '
            'Uma alteração é uma declaração do operador; indique a justificação.', multiline=True))
        classes = {row.get('evidence_class') for row in observations}
        state = ('conflict' if any(row.get('status')=='conflict' for row in observations) else
                 'provided' if classes & {'operator_assertion','manual_user'} else
                 'configured' if classes & {'file_configuration','recorded_configuration'} else 'observed')
        records[key] = {'value': ', '.join(labels), 'status': state if observations else 'missing',
            'source': [f.get('source',{}) for f in observations], 'note': 'As observações originais permanecem preservadas.'}
        link_key = 'architecture.relationships@' + hostname
        fields.append(Field(link_key, 'Ligações declaradas — ' + display, 'Arquitetura e funções',
            'Uma ligação por linha: FQDN do destino | tipo de ligação. Apenas servidores identificados; '
            'indique a fonte ou justificação na nota. Deixe vazio se não houver evidência.', True, True))
        records[link_key] = {'value':'', 'status':'optional', 'source':[], 'note':'Não são criadas ligações automaticamente.'}
    from .web.field_labels import sas94_field_label, sas94_group_label
    ordinals = {}
    from .platforms.sas94.branding import customer_website
    website = _website_field(customer_website(extracted, job.get('answers')))
    current = _review_coverage(bundle, job.get('answers') or {}, coverage.get('fields', []))
    for row in [website, *current, *extracted.get('_web_review_fields', [])]:
        if row.get('review_prompt') is False:
            continue
        key = row.get('answer_key') or row.get('field')
        if not key or key in records:
            continue
        if row.get('required') is False and row.get('status', 'not_found') in {'missing', 'not_found'}:
            row = dict(row, status='optional')
        # Rows remain scoped to their native stable host/row identifiers.
        row_id = key.split('@row:',1)[1] if '@row:' in key else None
        if row_id and row_id not in ordinals:
            ordinals[row_id] = len(ordinals)+1
        label = sas94_field_label(row,display_hosts,row_number=ordinals.get(row_id))
        group = sas94_group_label(row.get('section'))
        fields.append(Field(key, label, group, 'Fonte e âmbito conservados na revisão.',
                            not row.get('required', True), True))
        alternatives = _summary_conflict_candidates(bundle, row)
        sources = deepcopy(row.get('sources', []))
        for candidate in alternatives:
            source = candidate.get('source')
            if source and source not in sources:
                sources.append(source)
        records[key] = {**row, 'value': _as_text(row.get('value')),
                        'source': sources,
                        'note': row.get('reason') or '',
                        'status': row.get('status', 'not_found'),
                        'alternatives': alternatives}
    # Keep historical/manual-only answers visible, even if a new source set no
    # longer instantiates their original row. They are not silently discarded.
    for key, answer in job.get('answers', {}).items():
        if key not in records:
            answer = answer if isinstance(answer, dict) else {'value': answer}
            from .platforms.sas94.web_editing import web_row_schemas
            schema = next((s for s in web_row_schemas(bundle) if s['id']==answer.get('web_table')),None)
            group = ('Linhas acrescentadas — '+schema['label']) if schema else 'Respostas preservadas — rever âmbito'
            row_id = answer.get('web_row')
            if row_id and row_id not in ordinals:
                ordinals[row_id] = len(ordinals)+1
            label = sas94_field_label({'field':key,'label':answer.get('web_label')},
                display_hosts,row_number=ordinals.get(row_id))
            fields.append(Field(key,label,group,multiline=True))
            records[key] = {'value': _as_text(answer.get('value')), 'status': 'review',
                            'source': answer.get('source', ''), 'note': ('Linha acrescentada pelo técnico; complete os campos antes de gerar.' if schema else 'Resposta histórica: confirmar o âmbito atual.')}
    return fields, records


def validate_web_answer(platform, key, value, note, bundle=None):
    import re
    if platform == 'viya4':
        from .platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
        if key in PORTAL_EXCLUDED_KEYS:
            raise ValueError('Este campo é preenchido exclusivamente pela recolha e não aceita resposta manual.')
        from urllib.parse import urlparse
        from datetime import date, datetime
        from .platforms.viya4.fields import BY_KEY, CHOICES
        field = BY_KEY.get(key)
        # Empty values are retained as unanswered questions. Required-field
        # presentation is handled by the form and does not erase prior data.
        if key.startswith('urls.') and value:
            parsed = urlparse(value)
            if parsed.scheme not in {'http', 'https'} or not parsed.hostname:
                raise ValueError('Introduza um URL HTTP ou HTTPS válido.')
        if key in {'identity.ldap.host', 'deployment.server'} and value:
            if not re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?', value):
                raise ValueError('Introduza um hostname válido.')
        if field and field.input_type == 'date' and value:
            try:
                date.fromisoformat(value)
            except ValueError:
                raise ValueError('Introduza uma data válida no formato AAAA-MM-DD.') from None
        if field and field.input_type == 'datetime' and value:
            try:
                datetime.fromisoformat(value.replace('Z', '+00:00'))
            except ValueError:
                raise ValueError('Introduza uma data e hora válidas em formato ISO.') from None
        if key == 'cluster.availability_zone_scope' and value:
            try:
                number = int(value)
                if number < 0 or str(number) != value.strip(): raise ValueError
            except (TypeError, ValueError):
                raise ValueError('Introduza um número inteiro não negativo.') from None
        if field and field.input_type == 'number' and value:
            try:
                float(value)
            except (TypeError, ValueError):
                raise ValueError('Introduza um número válido.') from None
        choices = tuple(CHOICES.get(key, ()))
        if not choices and key == 'software.products' and bundle:
            record = (bundle.get('facts', {}).get(key, {}) if isinstance(bundle, dict) else {})
            if isinstance(record.get('value'), str):
                choices = tuple(line.strip() for line in record['value'].splitlines() if line.strip())
        if field and field.input_type in {'select', 'boolean'} and value and choices and value not in choices:
            raise ValueError('Selecione uma opção válida.')
        if field and field.input_type == 'multiselect' and choices and value:
            selected = {line.strip() for line in value.splitlines() if line.strip()}
            if not selected.issubset(set(choices)):
                raise ValueError('Selecione apenas opções conhecidas.')
        return
    if platform != 'sas94':
        return
    if key == 'identity.customer_website' and value:
        from .platforms.sas94.branding import website_url
        website_url(value)
    if key == 'document.version' and value and not re.fullmatch(r'v?[0-9]+[.][0-9]{1,2}', value):
        raise ValueError('A versão documental deve ter um formato como 1.01.')
    from .platforms.sas94.processing import validate_architecture_answer
    validate_architecture_answer(key, value, note, bundle)


def _manual_topology(bundle, answers):
    from .platforms.sas94.processing import manual_topology
    return manual_topology(bundle, answers)


def field_groups(job, lang='pt'):
    fields, records = fields_and_records(job)
    groups = {}
    group_labels = {
        'Instalação':'Installation', 'Documento':'Document', 'Intervenientes':'Personnel',
        'Incidentes e suporte':'Incidents and support', 'Cluster':'Cluster',
        'Armazenamento':'Storage', 'Identidade':'Identity', 'Segurança':'Security',
        'LDAP':'LDAP', 'URLs':'URLs', 'Deployment':'Deployment',
    }
    viya_gap_keys = None
    if job.get('platform') == 'viya4':
        persisted = (job.get('extracted') or {}).get('questionnaire_gaps')
        if isinstance(persisted, list):
            viya_gap_keys = {str(item.get('key', item)) for item in persisted}
    from .platforms.viya4.fields import PORTAL_EXCLUDED_KEYS
    for field in fields:
        if job.get('platform') == 'viya4' and field.key in PORTAL_EXCLUDED_KEYS:
            continue
        answer = job.get('answers', {}).get(field.key, {})
        if not isinstance(answer, dict):
            answer = {'value': answer}
        # Viya evidence is resolved before the portal is built.  A field with
        # one observed value is informationally complete and must not be sent
        # back as an editable portal question.  Conflicts remain visible for
        # explicit review, and unanswered fields continue into the form.
        if (job.get('platform') == 'viya4' and viya_gap_keys is not None
                and field.key not in viya_gap_keys and field.key not in job.get('answers', {})):
            continue
        # Availability zone has an explicit portal default of zero. Keep the
        # control visible so the user can confirm or change that default.
        portal_zero_default = (field.key == 'cluster.availability_zone_scope'
                               and records[field.key].get('value') == '0'
                               and records[field.key].get('source') == 'Portal default')
        if (job.get('platform') == 'viya4'
                and records[field.key].get('value')
                and records[field.key].get('status') not in {'review', 'conflict', 'missing', 'not_found', 'unresolved'}
                and not records[field.key].get('alternatives')
                and not portal_zero_default):
            continue
        descriptor = asdict(field)
        if lang == 'en':
            from .platforms.viya4.fields import ENGLISH
            descriptor['label'], descriptor['hint'] = ENGLISH.get(field.key, (field.label, field.hint or ''))
        if job.get('platform') == 'viya4':
            from .platforms.viya4.fields import CHOICES, ROLE_CHOICES, TABLE_SCHEMAS
            if field.key in TABLE_SCHEMAS:
                descriptor['hint'] = ''
            record = records[field.key]
            choices = list(CHOICES.get(field.key, ()))
            # Source-derived choices are allowed only when the collector
            # explicitly supplies them. A product value is split into lines
            # for a multiselect without inventing a catalogue.
            if not choices:
                source_choices = record.get('choices') or record.get('available_choices')
                if isinstance(source_choices, (list, tuple)):
                    choices = [str(item) for item in source_choices if str(item).strip()]
                elif field.key == 'software.products' and record.get('value'):
                    choices = [line.strip() for line in str(record['value']).splitlines() if line.strip()]
            descriptor['choices'] = choices
            if field.key in TABLE_SCHEMAS:
                descriptor['table_schema'] = TABLE_SCHEMAS[field.key]
                descriptor['role_choices'] = list(ROLE_CHOICES) if TABLE_SCHEMAS[field.key]['kind'] == 'personnel' else []
            if field.depends_on:
                dependency, expected = field.depends_on
                dep_answer = job.get('answers', {}).get(dependency, {})
                observed_dependency = records.get(dependency, {}).get('value', '')
                dep_value = observed_dependency or (dep_answer.get('value', '') if isinstance(dep_answer, dict) else dep_answer)
                descriptor['depends_visible'] = ((str(dep_value).strip().casefold() in {'yes','sim','true','1'}) if expected.casefold() == 'yes' else str(dep_value).strip().casefold() == expected.casefold())
            else:
                descriptor['depends_visible'] = True
            if field.key == 'cluster.infrastructure_as_code':
                descriptor['input_type'] = 'boolean'
            elif field.key == 'software.products' and descriptor['choices']:
                descriptor['input_type'] = 'multiselect'
            elif descriptor['choices'] and descriptor.get('input_type') == 'text':
                descriptor['input_type'] = 'select'
            elif field.key.startswith('urls.'):
                descriptor['input_type'] = 'url'
            elif field.key == 'cluster.availability_zone_scope':
                descriptor['input_type'] = 'number'
            elif field.key == 'engagement.start_date' or field.key == 'engagement.end_date':
                descriptor['input_type'] = 'date'
        descriptor['required'] = bool(not field.optional and not records[field.key].get('value')
                                      and not str(answer.get('value') or '').strip())
        descriptor['readonly'] = ((job.get('platform') == 'viya4' and bool(records[field.key].get('value')) and
                                   records[field.key].get('status') not in {'review', 'conflict', 'missing', 'not_found', 'unresolved'} and
                                   not records[field.key].get('alternatives') and not portal_zero_default)
                                  or source_controlled(job.get('platform','viya4'), field.key)
                                  or records[field.key].get('editable') is False
                                  or records[field.key].get('method') == 'template_standard')
        group_name = group_labels.get(field.group, field.group) if lang == 'en' else field.group
        groups.setdefault(group_name, []).append({'field': descriptor,
            'record': records[field.key], 'answer': answer})
    if lang == 'en':
        from .platforms.viya4.fields import ENGLISH, TABLE_SCHEMAS
        translated = []
        for field in fields:
            item = asdict(field)
            item['label'], item['hint'] = ENGLISH.get(field.key, (field.label, field.hint or ''))
            if field.key in TABLE_SCHEMAS:
                item['hint'] = ''
            translated.append(item)
        return groups, records, translated
    return groups, records, [asdict(field) for field in fields]


def source_controlled(platform, key):
    if platform != 'sas94':
        return False
    from .platforms.sas94.template import normalize_field
    base = normalize_field(key.split('@row:',1)[0])
    return base in {'servers[].summary.machine_name','servers[].installation.hostname','servers[].fqdn',
                    'software_order.installation_key','support.entitlement_statement'}


def _identity_sources(job, extracted, source_folder, scratch):
    """Compatibility entry; CLI and web use the same original-source lookup."""
    from .platforms.sas94.processing import identity_sources
    return identity_sources([contained(source_folder, row['stored']) for row in source_records(job)],
                            extracted, scratch)


def render_installation(job, extracted, target, number, *, source_folder=None, checkpoint=None):
    """Render one immutable publication and return structured validation."""
    target = Path(target)
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    if job.get('platform', 'viya4') == 'viya4':
        from .workflows import render_report
        if checkpoint:
            checkpoint('docx_rendering')
        logo = None
        logo_record = job.get('attachments', {}).get('customer_logo')
        if logo_record and source_folder:
            logo = contained(source_folder, logo_record['stored'])
        unresolved = render_report(extracted, deepcopy(job['answers']), target, number, job['versions'], logo=logo)
        return {'unresolved': unresolved, 'extracted': extracted, 'validation': {}, 'artifacts': {}}
    from .platforms.sas94.processing import generate
    source_paths = ([contained(source_folder, row['stored']) for row in source_records(job)]
                    if source_folder else [])
    from .platforms.sas94.logo_acquisition import LogoUnavailable, publication_branding
    fallback = job.get('attachments', {}).get('customer_logo')
    fallback_path = contained(source_folder, fallback['stored']) if fallback and source_folder else None
    logo_warning = None
    try:
        extracted, logo = publication_branding(extracted, (source_folder or target.parent) / 'branding',
                                              fallback_path, answers=job['answers'])
    except LogoUnavailable:
        logo = None
        logo_warning = 'Não foi possível obter ou validar o logótipo. O Word foi gerado sem o logótipo do cliente.'
    rendered = generate(extracted, target, answers=job['answers'], source_paths=source_paths, logo=logo,
                        **({'checkpoint': checkpoint} if checkpoint else {}))
    identity = rendered['identity_preparation']
    # Only UI metadata is added. A deep copy of the immutable evidence can
    # multiply the worker memory footprint for large multi-server collections.
    extracted = dict(extracted)
    if logo_warning:
        extracted['_web_logo_warning'] = logo_warning
    extracted['_web_coverage'] = rendered['coverage']
    extracted['_web_architecture'] = rendered.get('architecture_mapping', {})
    extracted['_web_identity'] = identity
    # Optional presentation omissions remain reviewable without placing their
    # diagnostics or unresolved values into the customer's technical tables.
    review_fields = []
    for mapping_key, family, section in (
        ('product_repositories_mapping', 'repositories', '4 SAS Product Repositories'),
        ('log_locations_mapping', 'logs', '4 Location of SAS log files')):
        for host in rendered.get(mapping_key, {}).get('hosts', []):
            for omission in host.get('omitted_rows', []):
                row = omission.get('row', {})
                record = row.get('path', {})
                answer_key = row.get('answer_key') or record.get('answer_key')
                if not answer_key:
                    continue
                field = 'servers[' + host['host'] + '].' + family + '.item.path'
                review_fields.append({**record, 'field': field, 'answer_key': answer_key,
                    'normalized_field': 'servers[].' + family + '.item.path',
                    'label': row.get('product'), 'host': host['host'], 'section': section,
                    'required': False, 'rendered_in_document': False,
                    'omission_reason': omission.get('reason'), 'editable': True})
    for host in rendered.get('product_folders_mapping', {}).get('hosts', []):
        for entry in host.get('omitted_optional', []):
            record = entry.get('location', {})
            answer_key = record.get('answer_key')
            if not answer_key:
                continue
            field = 'servers[' + host['host'] + '].installation_folders.item.installation_folder'
            review_fields.append({**record, 'field': field, 'answer_key': answer_key,
                'normalized_field': 'servers[].installation_folders.item.installation_folder',
                'label': entry.get('product', {}).get('value'), 'host': host['host'],
                'section': '4 SAS Product Bundle installation folders', 'required': False,
                'rendered_in_document': False, 'omission_reason': entry.get('reason'), 'editable': True})
    extracted['_web_review_fields'] = review_fields
    statuses = rendered['coverage'].get('summary', {}).get('statuses', {})
    unresolved = sum(value for key, value in statuses.items()
                     if key in {'not_found', 'missing', 'conflict', 'review', 'unresolved'})
    artifacts = {key: rendered[key] for key in
        ('coverage', 'provenance', 'validation', 'architecture_mapping', 'toc_mapping', 'architecture_artifacts',
         'product_folders_mapping', 'key_configuration_mapping', 'product_repositories_mapping',
         'log_locations_mapping', 'remaining_sections_mapping', 'baseline_comparison') if key in rendered}
    return {'unresolved': unresolved, 'extracted': extracted,
            'validation': rendered.get('validation', {}), 'artifacts': artifacts}


def installation_summary(job):
    data = job.get('extracted') or {}
    if job.get('platform', 'viya4') == 'viya4':
        return data.get('summary', {})
    topology_code = job.get('topology')
    if not topology_code and data:
        topology_code = catalogue_labels('sas94', data, job.get('answers') or {})[2]
    return {'platform': PLATFORMS['sas94'], 'topology': TOPOLOGIES.get(topology_code, 'Por confirmar'),
            'hosts': _source_hosts(data), 'client': data.get('client'),
            'environment': data.get('environment'), 'sources': len(data.get('sources', [])),
            'collected_at': min((str(s['collected_at']) for s in data.get('sources', []) if s.get('collected_at')), default='')}
