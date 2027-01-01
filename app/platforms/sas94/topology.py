"""Installation topology observations. A configured host or scheduler limit is not live state."""
from collections import defaultdict
import json
from pathlib import PurePosixPath
import re

from .parsers import xml_tree

KEY = 'inventory.topology_signals'
DNS = re.compile(r'[A-Za-z0-9][A-Za-z0-9.-]{0,252}')


def host_table(text, name):
    """Read only the Host section and exact columns. Ignore host groups and selectors."""
    active = False
    columns = []
    for line, raw in enumerate(text.splitlines(), 1):
        fields = raw.partition('#')[0].split()
        if not fields:
            continue
        if [v.lower() for v in fields] == ['begin', 'host']:
            active, columns = True, []
        elif fields[0].lower() == 'end':
            active = False
        elif active and not columns:
            columns = [v.upper() for v in fields]
        elif active and len(fields) == len(columns):
            row = dict(zip(columns, fields))
            host = row.get('HOST_NAME' if name == 'lsb.hosts' else 'HOSTNAME', '')
            if not DNS.fullmatch(host) or host.lower() in {'default','others','all'}:
                continue
            if name == 'lsb.hosts' and re.fullmatch(r'[0-9]{1,6}', row.get('MXJ','')):
                yield {'kind':'lsf_slots', 'host':host, 'slots':int(row['MXJ'])}, line
            elif name.startswith('lsf.cluster.') and row.get('SERVER') in {'0','1'}:
                yield {'kind':'lsf_member', 'host':host}, line


def topology_markers(path, raw):
    name = PurePosixPath(path).name
    if name.startswith('lsf.cluster.') or name == 'lsb.hosts':
        yield from host_table(raw.decode('utf-8-sig','replace'), name)
        return
    if name.lower().startswith('sgmgconfig.') and name.lower().endswith('.cfg'):
        try:
            config = json.loads(raw)
        except (ValueError, RecursionError):
            return
        if isinstance(config, dict) and any(k.casefold() in {'queues','hosttypes','hosts','hostgroups'} for k in config):
            yield {'kind':'swo_export'}, 1
        return
    if name in {'grid.hosts','gridhosts'} and ('TKGrid' in PurePosixPath(path).parts or 'HighPerformanceConfiguration' in PurePosixPath(path).parts):
        for line, text in enumerate(raw.decode('ascii','replace').splitlines(), 1):
            host = text.partition('#')[0].strip()
            if DNS.fullmatch(host):
                yield {'kind':'tkgrid_member','host':host}, line
        return
    if name == 'metadataConfig.xml':
        try:
            root = xml_tree(raw)
        except (ValueError,SyntaxError):
            return
        servers = {node.get('host') for node in root.iter('{*}Server') if DNS.fullmatch(node.get('host',''))}
        if len(servers) >= 3:
            yield {'kind':'metadata_peers'}, root.sourceline
        return
    expr = None
    if path.endswith('/Grid/sgmg.sh'):
        expr, kind = r'^\s*(?:exec\s+)?[^#;]*[/"]sgmg(?:["\s]|$)', 'swo_launcher'
    elif path.endswith('/Web/WebServer/conf/swo.conf'):
        expr, kind = r'^\s*BalancerMember\s+https?://[^\s]+\s+.*\blbset=\d+', 'swo_route'
    elif name == 'js.conf':
        expr, kind = r'^\s*JS_HOST\s*=\s*[A-Za-z0-9.-]+\s*$', 'process_manager'
    elif name == 'sasv9_nocluster.cfg' and '/MetadataServer/' in path:
        expr, kind = r'^\s*-(?:objectserverparms|config)\s+', 'metadata_nocluster'
    elif name in {'setenv.sh','wrapper.conf'} and '/Web/WebAppServer/' in path:
        expr, kind = r'^\s*(?:export\s+)?(?:JVM_OPTS|JAVA_OPTS|CATALINA_OPTS|wrapper\.java\.additional\.\d+)=[^#]*?(?<!\S)-Dcom\.sas\.server\.isclustered=true(?=[\s"\']|$)', 'was_cluster'
    elif name.lower().endswith('.sas'):
        expr, kind = r'^\s*libname\s+\w+\s+sasiola\s+[^;]*\bstartserver\s*=\s*(?:yes|on|1)\b[^;]*;', 'lasr_smp'
    if name.lower().endswith('.sas'):
        for line, text in enumerate(raw.decode('utf-8','replace').splitlines(), 1):
            if re.fullmatch(r'\s*proc\s+lasr\b[^;]*;\s*', text, re.I):
                yield {'kind':'lasr_distributed'}, line
    if expr:
        for line, text in enumerate(raw.decode('utf-8','replace').splitlines(), 1):
            if re.match(expr,text,re.I):
                yield {'kind':kind}, line


def axes(resolver):
    from .capture_scope import capture_identity
    catalog = {s['id']:s for s in resolver.bundle.get('sources', [])}
    scopes = defaultdict(set)
    refs = defaultdict(list)
    for fact in resolver.facts_by_key({KEY, 'inventory.grid_observations', 'system.processes'}):
        scope, source = fact.get('scope', {}), fact.get('source') or {}
        v = fact.get('value')
        if fact.get('status') != 'confirmed' or not scope.get('host') or not source.get('sha256'):
            continue
        if fact['key'] == 'system.processes' and isinstance(v,list):
            if any(isinstance(p,dict) and p.get('name')=='jfd' and
                   PurePosixPath(p.get('executable') or '').name=='jfd' for p in v):
                refs['jfd_process'].append(source)
            continue
        if not isinstance(v,dict):
            continue
        kind = v.get('kind')
        if fact['key'] == 'inventory.grid_observations' and v.get('probe') in {'lsid','bhosts'} and v.get('records'):
            kind = 'lsf_runtime'
        if not isinstance(kind,str):
            continue
        capture = capture_identity(fact, catalog)
        scope_key = scope['host'], capture
        scopes[scope_key].add(kind)
        refs[kind].append(source)
    providers = set()
    for markers in scopes.values():
        if 'lsf_runtime' in markers or {'lsf_slots','lsf_member'} <= markers:
            providers.add('IBM_SPECTRUM_LSF')
        if len({'swo_export','swo_launcher','swo_route'} & markers) >= 2:
            providers.add('SAS_WORKLOAD_ORCHESTRATOR')
    modes = set()
    for markers in scopes.values():
        if 'lasr_smp' in markers:
            modes.add('SMP_LASR')
        if {'tkgrid_member','lasr_distributed'} <= markers:
            modes.add('DISTRIBUTED_LASR')
    return {
        'process_manager': 'OBSERVED' if refs.get('jfd_process') else 'CONFIGURED' if refs.get('process_manager') else 'UNKNOWN',
        'grid_provider': 'DUAL_UNVERIFIED' if len(providers)>1 else next(iter(providers),'UNKNOWN'),
        'metadata_ha_mode': 'CLUSTERED' if any({'metadata_peers','metadata_nocluster'} <= markers for markers in scopes.values()) else 'UNKNOWN',
        'was_clustering_mode': 'CLUSTERING_CONFIGURED' if refs.get('was_cluster') else 'UNKNOWN',
        'lasr_mode': 'MULTIPLE_CONFIGURATIONS' if len(modes)>1 else next(iter(modes),'UNKNOWN'),
        'shared_fs_layout': 'SHARED' if resolver.bundle.get('consolidation',{}).get('shared_files') else 'UNKNOWN',
        'sources': dict(refs),
    }


def shared_files(bundles):
    """Group identical captured bytes on a corroborated remote export and relative path.

    The raw source and fact identities remain independent for each host. A nested
    local mount shadows its shared parent even when the file contents match.
    """
    from .capture_scope import capture_identity
    groups = defaultdict(list)
    for bundle in bundles:
        catalog = {s['id']:s for s in bundle['sources']}
        mounts = defaultdict(lambda: defaultdict(set))
        for fact in bundle['facts']:
            if (fact['key'] != 'system.storage' or fact['status'] != 'confirmed'
                    or not isinstance(fact['value'],list)):
                continue
            capture = capture_identity(fact,catalog)
            if capture[0] != 'package':
                continue
            for fs in fact['value']:
                if not isinstance(fs,dict) or not isinstance(fs.get('mount_point'),str):
                    continue
                mounts[fact['scope'].get('host'),capture][fs['mount_point']].add(
                    (fs.get('filesystem_type'),fs.get('source'),fact['id']))
        for source in bundle['sources']:
            path = PurePosixPath(source['path'])
            if not path.is_absolute() or '..' in path.parts or source.get('hash_basis') != 'source_content':
                continue
            host = source.get('collection_host')
            table = mounts.get((host,capture_identity({'source':{'source_id':source['id']}},catalog)))
            if not table:
                continue
            for parent in (path,*path.parents):
                if str(parent) not in table:
                    continue
                rows = table[str(parent)]
                choices = {(typ,dev) for typ,dev,_ in rows}
                if len(choices)==1:
                    typ, dev = next(iter(choices))
                    if isinstance(dev,str) and ((typ in {'nfs','nfs4'} and ':/' in dev)
                                                or (typ in {'cifs','smb3'} and dev.startswith('//'))):
                        groups[(dev,str(path.relative_to(parent)),source['sha256'])].append({
                            'host':host,'source_id':source['id'],'mount_fact_ids':sorted(r[2] for r in rows)})
                break
    return [{'export':dev,'relative_path':path,'sha256':digest,'observations':items}
            for (dev,path,digest),items in sorted(groups.items()) if len({r['host'] for r in items})>1]


def installation_scopes(facts, host):
    """Associate home and level only within a single installation response source."""
    groups = defaultdict(lambda: defaultdict(list))
    for f in facts:
        if f['key'] in {'configuration.SAS_HOME','configuration.CONFIGURATION_DIRECTORY','configuration.CONFIGURATION_LEVEL'}:
            if isinstance(f['value'],str) and f.get('source',{}).get('source_id'):
                groups[f['source']['source_id']][f['key'].split('.',1)[1]].append(f)
    result = {}
    for fields in groups.values():
        values = {k:{f['value'] for f in rows} for k,rows in fields.items()}
        if not values.get('SAS_HOME') or any(len(v)!=1 for v in values.values()):
            continue
        home = next(iter(values['SAS_HOME']))
        root = next(iter(values.get('CONFIGURATION_DIRECTORY',())),None)
        level = next(iter(values.get('CONFIGURATION_LEVEL',())),None)
        if not root or not root.startswith('/') or not home.startswith('/'):
            continue
        if level and re.fullmatch(r'Lev\d+', level) and PurePosixPath(root).name != level:
            root = str(PurePosixPath(root)/level)
        if not re.fullmatch(r'Lev\d+',PurePosixPath(root).name):
            continue
        result.setdefault((host,home,root),[]).extend(f['source'] for rows in fields.values() for f in rows)
    return [dict(host_key=h,sas_home_id=home,lev_id=level,sources=refs)
            for (h,home,level),refs in sorted(result.items())]
