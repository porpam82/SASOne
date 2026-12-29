"""Source-backed deployment backup configuration; no default vault invention."""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from .engagement import missing
from .parsers import safe_value


COMMON_VAULT = 'svrbakupevm.shared.vault.dir'
NOT_CONFIGURED = 'Not configured — Local vaults are used'


def _selected_midtier_source(model, source_group):
    """Use collector role selection to bind local vault evidence to Midtier."""
    packages = model.r.bundle.get('collection_packages', [])
    if not packages:
        return True
    collection_id = str(source_group or '').split(':', 1)[0]
    package = next((row for row in packages if row.get('collection_id') == collection_id), None)
    if not package:
        return False
    # Older evidence envelopes do not carry the role-selection field.  Keep
    # their explicit BackupServer.ini evidence eligible, while applying the
    # Midtier boundary whenever the collector recorded selected roles.
    roles = package.get('selected_roles') or []
    return not roles or 'middle-tier' in roles


def _common_vault(model):
    record = model.r.config([COMMON_VAULT])
    if record.get('value') and _absolute_path(record.get('value')):
        return record
    return None


def _absolute_path(value):
    return (isinstance(value, str) and value.startswith('/') and value != '/'
            and not re.search(r'[\x00-\x1f\x7f$`@\\]|(^|/)\.\.(/|$)', value)
            and safe_value(value) == value)


def local_vaults(model):
    """A configured local path is not a Common Vault or a backup-success claim."""
    from .remaining_data import rec
    from .component_scope import metadata_snapshot
    groups = defaultdict(list)
    for fact in model.r.facts:
        value = fact.get('value')
        source = fact.get('source', {}).get('path') or ''
        host = fact.get('scope', {}).get('host')
        source_group = fact.get('scope', {}).get('source_group')
        if (fact.get('key') != 'sas.deployment_backup' or not isinstance(value, dict)
                or fact.get('status') not in model.scope.accepted | {'conflict'}
                or fact.get('evidence_class') != 'file_configuration'
                or value.get('record_type') != 'local_configuration'
                or value.get('property') != 'backupserver.vault.dir'
                or not _absolute_path(value.get('value'))
                or not source.endswith('/Backup/BackupServer.ini')
                or not re.fullmatch(r'[0-9a-f]{64}',fact.get('source',{}).get('sha256') or '')
                or type(fact.get('source',{}).get('line')) is not int
                or fact['source']['line'] < 1
                or metadata_snapshot(source)
                or re.search(r'/Backup/Vault/\d{4}-\d{2}-\d{2}T\d{2}_\d{2}_\d{2}(?:/|$)',source,re.I)
                or not host):
            continue
        if not _selected_midtier_source(model, source_group):
            continue
        # The path value is not part of the configuration's identity. Two
        # observations of one configuration cannot both establish a winner.
        groups[(host,str(PurePosixPath(source)))].append(fact)
    found = []
    for (host,source), facts in sorted(groups.items()):
        paths = sorted({str(PurePosixPath(fact['value']['value'])) for fact in facts})
        if len(paths) != 1 or any(fact['status'] == 'conflict' for fact in facts):
            record = missing('Local deployment-vault observations disagree for the same host and configuration.', 'conflict')
            record.update(candidates=paths,highlight=True)
            record['sources'] = []
            for fact in facts:
                if fact['source'] not in record['sources']:
                    record['sources'].append(fact['source'])
        else:
            record = rec(paths[0], facts, 'Explicit local deployment-vault path in the owning BackupServer.ini; not a Common Vault, filesystem existence or backup-success test.')
            record.update(highlight=False,evidence_state='verified_configuration',runtime_tested=False)
        record.update(host=host,configuration_file=source,vault_type='local',existence_verified=False)
        common = _common_vault(model)
        if common and common.get('value') != record.get('value'):
            record = dict(common, host=host, configuration_file=source, vault_type='local',
                          existence_verified=False, highlight=False,
                          evidence_state='verified_configuration',
                          reason='Common vault is primary for the Midtier Local Vault row. BackupServer.ini is retained as fallback evidence only.')
        found.append(record)
    return found


def displayed_vaults(model, records):
    """Collapse identical configured paths only with evidence for every machine."""
    from .installation_distribution import DistributionData
    from .host_identity import dns_name
    if not records:
        return
    owners = [host.get('hostname') or host.get('fqdn') for host in model.r.hosts]
    paths = {r.get('value') for r in records}
    complete = owners and all(any(model.r.same_host(r['host'], owner) for r in records) for owner in owners)
    if len(records) > 1 and complete and len(paths) == 1 and None not in paths:
        combined = dict(records[0], local_configurations=records)
        del combined['host'], combined['configuration_file']
        for key in ('sources', 'fact_ids'):
            combined[key] = []
            for record in records:
                combined[key].extend(item for item in record.get(key, []) if item not in combined[key])
        yield '', combined
        return
    identities = DistributionData(model.r)
    multiple = len(owners) > 1 or len({r['host'] for r in records}) > 1
    for record in records:
        if not multiple:
            yield '', record
            continue
        identity = identities.pick('system.fqdn', record['host'], {'live_system', 'supplied_linux_capture'})
        try:
            name = dns_name(identity.get('value') or '', fqdn=True)
        except ValueError:
            name = 'To be confirmed'
        yield name, dict(record, host_identity=identity)


def vault_narrative(model, displayed, common=None):
    """Reuse the local table evidence without applying one level to another."""
    records = [row for _, row in displayed]
    # The Deployment Backup and Recovery Tool's configured common vault is
    # the approved path sentence when no per-host BackupServer.ini local vault
    # was captured. It is distinct from the Metadata Server backup directory.
    common = common or model.r.config([COMMON_VAULT])
    if common.get('value') and _absolute_path(common.get('value')):
        return dict(common, highlight=False, evidence_state='verified_configuration',
                    reason='Configured common vault of the SAS Deployment Backup and Recovery Tool is primary. BackupServer.ini is fallback evidence for the Midtier Local Vault row.')
    owners = [h.get('hostname') or h.get('fqdn') for h in model.r.hosts]
    if (not owners or not records or any(not r.get('value') for r in records)
            or not all(any(model.r.same_host(owner, item['host']) for r in records
                           for item in r.get('local_configurations', [r])) for owner in owners)
            or any(owner == 'To be confirmed' for owner, _ in displayed)):
        return dict(missing('No complete, unambiguous local vault assignment.'), highlight=True)
    if len(records) == 1:
        return records[0]
    lines, sources, ids = [], [], []
    for owner, row in displayed:
        labels = [owner] if owner else []
        if sum(other['host'] == row['host'] for other in records) > 1:
            labels.append(str(PurePosixPath(row['configuration_file']).parents[1]))
        lines.append((' — '.join(labels) + ': ' if labels else '') + row['value'])
        for record in (row, row.get('host_identity', {})):
            sources.extend(record.get('sources', []))
            ids.extend(record.get('fact_ids', []))
    return dict(value=', '.join(lines), status='confirmed', method='derived',
                sources=sources, fact_ids=list(dict.fromkeys(ids)), highlight=False)


def _backup_tool_version(model):
    """Resolve the tool version from its active component/configuration evidence.

    The installation registry does not consistently carry the product's display
    name.  The owning ``svrbakupevm`` component and its active configuration
    property do, so that evidence takes precedence over a registry lookup.
    """
    records = [model.property('svrbakupevm', 'svrbakupevm.configobj.version'),
               model.r.config(['svrbakupevm.configobj.version'])]
    valid = [record for record in records
             if record.get('value') not in (None, '')
             and record.get('status') in model.scope.accepted]
    values = {str(record['value']) for record in valid}
    if len(values) > 1:
        return dict(missing('Conflicting active SAS Deployment Backup and Recovery Tool versions.'),
                    status='conflict',
                    candidates=[{'value': record.get('value'), 'source': record.get('sources', [])}
                                for record in valid])
    if valid:
        selected = dict(valid[0])
        sources = []
        for record in valid:
            for source in record.get('sources', []):
                if source not in sources:
                    sources.append(source)
        selected['sources'] = sources
        selected['reason'] = 'Active svrbakupevm component/configuration property; no version is inferred from the general SAS release.'
        return selected
    return model.product_version('SAS Deployment Backup and Recovery Tool')


def backup(model):
    """Only an explicit empty successful property means an absent Common Vault.

    Metadata query failure, an omitted property, a local directory's existence,
    an empty REST collection and the documented default establish no absence.
    """
    evidence, values, invalid = [], [], []
    for oid in model.m.class_ids('svrbakupevm'):
        if oid not in model.m.ids('SoftwareComponent'):
            continue
        select=lambda identity:model.m.properties.get((identity,COMMON_VAULT), [])
        local=[row for identity in model.m._ids_for(oid) for row in select(identity)]
        rows=model.m._conflicting_observations(oid,local,select,lambda row:row.get('value'))
        for row in rows:
            source=dict(row.get('source') or {})
            source.update(object_id=row.get('original_object_id',oid),property=COMMON_VAULT)
            for key in ('property_line','record_source'):
                if row.get(key) is not None:source[key]=row[key]
            row={**row,'source':source}
            value=row.get('value')
            if value == '':
                evidence.append(row);values.append(NOT_CONFIGURED)
            elif _absolute_path(value):
                evidence.append(row);values.append(value)
            else:
                invalid.append(row)
    # Live collections also carry the same typed properties as ordinary
    # `sas.configuration` facts.  Preserve those facts when the metadata XML
    # projection is unavailable, rather than losing a confirmed value during
    # consolidation.
    for fact in model.r.facts:
        value = fact.get('value')
        if (fact.get('key') != 'sas.configuration' or not isinstance(value, dict)
                or value.get('key') != COMMON_VAULT
                or fact.get('status') not in model.scope.accepted
                or fact.get('evidence_class') != 'file_configuration'):
            continue
        evidence.append(fact)
        values.append(value.get('value'))
    common=model.m.record(evidence,values,'Explicit configured common-vault property; an empty successfully read value confirms it is not configured. No value is inferred from failed queries or a local default.')
    typed_vault = model.r.config([COMMON_VAULT])
    if common.get('value') is None and typed_vault.get('value') is not None:
        common = typed_vault
        common = dict(common, derivation='Explicit typed configuration property from the owning captured configuration file.')
    if invalid:
        model.issues.append({'section':'backup','reason':'Common-vault configuration is not an established absolute path.','sources':invalid})
        if common.get('value'):
            common=missing('Common-vault observations include unresolved or invalid values.')
    if common.get('value') == NOT_CONFIGURED:
        common.update(highlight=False,evidence_state='confirmed_absence',configuration_verified=True,runtime_tested=False)
    elif common.get('value'):
        common.update(highlight=False,evidence_state='verified_configuration',configuration_verified=True,runtime_tested=False)
    else:
        common['highlight']=True
    common['local_vaults']=local_vaults(model)
    retention=model.property('svrbakupevm','svrbakupevm.retention.period.days')
    typed_retention = model.r.config(['svrbakupevm.retention.period.days'])
    if typed_retention.get('value') is not None:
        retention = typed_retention
    if retention.get('status') in {'missing', 'not_found'} or retention.get('highlight'):
        candidates = [fact for fact in model.r.facts
                      if fact.get('key') == 'sas.configuration'
                      and isinstance(fact.get('value'), dict)
                      and fact['value'].get('key') == 'svrbakupevm.retention.period.days'
                      and fact.get('status') in model.scope.accepted
                      and fact.get('evidence_class') == 'file_configuration']
        if candidates:
            from .remaining_data import rec
            vals = {str(f['value'].get('value')) for f in candidates}
            if len(vals) == 1 and next(iter(vals)).isdigit():
                retention = rec(next(iter(vals)), candidates,
                                'Explicit configured backup retention property from the owning configuration file.')
    if retention.get('value') is not None and not re.fullmatch(r'[0-9]+',str(retention['value'])):
        evidence=retention
        retention=missing('Backup retention was not a configured nonnegative integer number of days.')
        retention['sources']=evidence.get('sources',[])
    return [common,retention,_backup_tool_version(model)]
