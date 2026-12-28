"""Allowlisted source readers. Never execute files, decode secret resources, or infer products from pods."""
import base64
import hashlib
import json
import re
import stat
import tarfile
from io import BytesIO
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from zipfile import ZipFile

import yaml

from ...redaction import redact
from ...provenance import GENERATED, origin
from .url_presentation import url_exclusion_reason

APP_PATHS = {
    '/sasvisualanalytics': 'visual_analytics', '/saslanding': 'landing',
    '/sasenvironmentmanager': 'environment_manager', '/sasstudio': 'studio',
    '/sasinformationcatalog': 'information_catalog', '/sasmodelstudio': 'model_studio',
    '/sasmodelmanager': 'model_manager', '/sasthemedesigner': 'theme_designer',
    '/opensearch': 'opensearch_dashboards', '/grafana': 'grafana',
}

MAX_PROJECT_ENTRIES = 10000
MAX_PROJECT_EXPANDED_BYTES = 200 * 1024 * 1024
MAX_PROJECT_MEMBER_BYTES = 25 * 1024 * 1024
MAX_LICENSE_BYTES = 1024 * 1024
MAX_DEPLOYMENT_ASSET_MEMBERS = 10000
MAX_DEPLOYMENT_ASSET_MEMBER_BYTES = 25 * 1024 * 1024
MAX_DEPLOYMENT_ASSET_EXPANDED_BYTES = 200 * 1024 * 1024

DEPLOYMENT_ASSET_NAME = re.compile(
    r'^SASViyaV4_(?P<order>[A-Za-z0-9-]+)_(?P<cadence>lts|stable)_'
    r'(?P<version>20\d{2}\.\d{2}(?:\.\d+)?)_(?P<release>\d{8}\.\d+)'
    r'_deploymentAssets_\d+\.tgz$', re.I)
DEPLOYMENT_CADENCE_MEMBER = 'sas-bases/.orchestration/cadence.yaml'


class SourceLoader(yaml.SafeLoader):
    """Read configuration only: no aliases, custom tags, duplicates or deep trees."""
    def __init__(self, stream):
        super().__init__(stream)
        self.node_count = self.node_depth = 0

    def compose_node(self, parent, index):
        self.node_count += 1
        self.node_depth += 1
        try:
            if self.node_count > 500000 or self.node_depth > 64 or self.check_event(yaml.AliasEvent):
                raise ValueError('Project YAML exceeds the supported structural limits.')
            return super().compose_node(parent, index)
        finally:
            self.node_depth -= 1

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        try:
            if len(keys) != len(set(keys)):
                raise ValueError('Project YAML has duplicate keys.')
        except TypeError as exc:
            raise ValueError('Project YAML keys must be scalar.') from exc
        return super().construct_mapping(node, deep=deep)


def validated_project_members(archive):
    """Validate the whole ZIP before reading any selected member; never extract."""
    members = archive.infolist()
    if len(members) > MAX_PROJECT_ENTRIES:
        raise ValueError('Project ZIP contains too many entries.')
    names, expanded = set(), 0
    for item in members:
        raw = item.orig_filename
        path = PurePosixPath(raw)
        normalized = str(path)
        if (not raw or len(raw) > 1024 or len(path.parts) > 32 or path.is_absolute() or '..' in path.parts or '\\' in raw or '\x00' in raw
                or re.match(r'^[A-Za-z]:', raw) or normalized in {'', '.'} or normalized in names):
            raise ValueError('Project ZIP contains an unsafe or duplicate path.')
        names.add(normalized)
        mode = stat.S_IFMT(item.external_attr >> 16)
        if mode not in {0, stat.S_IFREG, stat.S_IFDIR} or item.flag_bits & 1:
            raise ValueError('Project ZIP contains links, special files or encrypted entries.')
        if item.file_size < 0 or item.file_size > MAX_PROJECT_MEMBER_BYTES:
            raise ValueError('Project ZIP member exceeds the read limit.')
        expanded += item.file_size
        if expanded > MAX_PROJECT_EXPANDED_BYTES:
            raise ValueError('Project ZIP exceeds the expanded-size limit.')
    return members


def _project_read(archive, name, limit=MAX_PROJECT_MEMBER_BYTES):
    item = archive.getinfo(name)
    if item.file_size > limit:
        raise ValueError('Project source exceeds the read limit.')
    with archive.open(item) as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit or len(raw) != item.file_size:
        raise ValueError('Project source size differs from the ZIP manifest.')
    return raw


def _yaml_documents(raw):
    if len(raw) > MAX_PROJECT_MEMBER_BYTES:
        raise ValueError('Project YAML exceeds the read limit.')
    try:
        return list(yaml.load_all(raw, Loader=SourceLoader))
    except yaml.YAMLError as exc:
        # Parser exceptions can quote source lines containing credentials.
        raise ValueError('Project YAML is malformed or has an unsupported tag.') from None


def _yaml_mapping(raw):
    documents = _yaml_documents(raw)
    if len(documents) != 1 or not isinstance(documents[0], dict):
        raise ValueError('Expected one YAML configuration object.')
    return documents[0]


def parse_deployment_asset_name(name):
    """Parse only the non-secret identity encoded in a deployment asset name."""
    filename = PurePosixPath(str(name)).name
    match = DEPLOYMENT_ASSET_NAME.fullmatch(filename)
    if not match:
        raise ValueError('Deployment asset filename does not match the supported SAS Viya pattern.')
    return {
        'order_number': match['order'],
        'cadence': match['cadence'].lower(),
        'version': match['version'],
        'release': match['release'],
        'release_timestamp': match['release'],
        'filename': filename,
    }


def read_deployment_cadence(raw, source='sas-bases/.orchestration/cadence.yaml'):
    """Read safe cadence metadata without reading any licence or deployment secret."""
    if not isinstance(raw, (bytes, bytearray)):
        raise ValueError('Deployment cadence must be bytes.')
    if len(raw) > MAX_DEPLOYMENT_ASSET_MEMBER_BYTES:
        raise ValueError('Deployment cadence exceeds the read limit.')
    config = _yaml_mapping(bytes(raw))
    spec = config.get('spec')
    if not isinstance(spec, dict):
        raise ValueError('Deployment cadence has no spec mapping.')
    required = ('name', 'version', 'release')
    if any(not isinstance(spec.get(key), str) or not spec[key].strip() for key in required):
        raise ValueError('Deployment cadence is missing required metadata.')
    cadence = spec['name'].strip().lower()
    if cadence not in {'lts', 'stable'}:
        raise ValueError('Deployment cadence has an unsupported cadence name.')
    version = spec['version'].strip()
    release = spec['release'].strip()
    if not re.fullmatch(r'20\d{2}\.\d{2}(?:\.\d+)?', version):
        raise ValueError('Deployment cadence has an invalid version.')
    if not re.fullmatch(r'\d{8}\.\d+', release):
        raise ValueError('Deployment cadence has an invalid release.')
    return {
        'cadence': cadence,
        'version': version,
        'release': release,
        'display_name': str(spec.get('displayName', '')).strip(),
        'path': source,
        'sha256': hashlib.sha256(bytes(raw)).hexdigest(),
    }


def compare_deployment_asset_metadata(filename_metadata, cadence_metadata):
    """Compare filename and cadence metadata while retaining every conflict."""
    pairs = (('cadence', 'cadence'), ('version', 'version'), ('release', 'release'))
    conflicts = [key for key, field in pairs
                 if filename_metadata.get(key) != cadence_metadata.get(field)]
    status = 'observed_from_deployment_package' if not conflicts else 'review'
    return {'status': status, 'conflicts': conflicts,
            'filename': {key: filename_metadata.get(key) for key, _ in pairs},
            'cadence': {key: cadence_metadata.get(field) for key, field in pairs}}


def _safe_tar_members(raw):
    try:
        archive = tarfile.open(fileobj=BytesIO(raw), mode='r:gz')
    except (tarfile.TarError, OSError):
        raise ValueError('Deployment asset is not a valid gzip TAR.') from None
    try:
        members = archive.getmembers()
        if len(members) > MAX_DEPLOYMENT_ASSET_MEMBERS:
            raise ValueError('Deployment asset contains too many members.')
        names, expanded = set(), 0
        for member in members:
            path = PurePosixPath(member.name)
            normalized = str(path)
            if (not member.name or '\\' in member.name or path.is_absolute() or '..' in path.parts or
                    normalized in {'', '.'} or normalized in names or
                    member.issym() or member.islnk() or not (member.isdir() or member.isfile())):
                raise ValueError('Deployment asset contains an unsafe member path.')
            names.add(normalized)
            if member.size < 0 or member.size > MAX_DEPLOYMENT_ASSET_MEMBER_BYTES:
                raise ValueError('Deployment asset member exceeds the read limit.')
            expanded += member.size
            if expanded > MAX_DEPLOYMENT_ASSET_EXPANDED_BYTES:
                raise ValueError('Deployment asset exceeds the expanded-size limit.')
        return archive, members
    except Exception:
        archive.close()
        raise


def inspect_deployment_package(path):
    """Inspect deployment package metadata from a TGZ or a ZIP containing one."""
    path = Path(path)
    outer_raw = path.read_bytes()
    package_sha256 = hashlib.sha256(outer_raw).hexdigest()
    asset_raw, asset_path = outer_raw, path.name
    if path.suffix.lower() == '.zip':
        with ZipFile(BytesIO(outer_raw)) as archive:
            validated_project_members(archive)
            candidates = [item for item in archive.infolist()
                          if DEPLOYMENT_ASSET_NAME.fullmatch(PurePosixPath(item.filename).name)]
            if len(candidates) != 1:
                raise ValueError('ZIP must contain exactly one supported deployment asset.')
            item = candidates[0]
            if item.file_size > MAX_DEPLOYMENT_ASSET_EXPANDED_BYTES:
                raise ValueError('Deployment asset exceeds the read limit.')
            asset_raw = _project_read(archive, item.filename, MAX_DEPLOYMENT_ASSET_EXPANDED_BYTES)
            asset_path = item.filename
    filename_metadata = parse_deployment_asset_name(asset_path)
    asset_sha256 = hashlib.sha256(asset_raw).hexdigest()
    tar, members = _safe_tar_members(asset_raw)
    try:
        cadence_member = next((item for item in members if item.name == DEPLOYMENT_CADENCE_MEMBER), None)
        if cadence_member is None:
            raise ValueError('Deployment asset is missing cadence.yaml.')
        stream = tar.extractfile(cadence_member)
        cadence_raw = stream.read(cadence_member.size) if stream else b''
    finally:
        tar.close()
    cadence_metadata = read_deployment_cadence(cadence_raw, DEPLOYMENT_CADENCE_MEMBER)
    comparison = compare_deployment_asset_metadata(filename_metadata, cadence_metadata)
    source = 'deployment_package'
    provenance_status = 'observed_from_deployment_package'
    asset_source = {'path': asset_path, 'sha256': asset_sha256, 'source': source,
                    'provenance_status': provenance_status}
    cadence_source = {'path': cadence_metadata['path'], 'sha256': cadence_metadata['sha256'],
                      'source': source, 'provenance_status': provenance_status}
    filename_version = ' '.join((filename_metadata['cadence'], filename_metadata['version'],
                                 filename_metadata['release']))
    cadence_version = ' '.join((cadence_metadata['cadence'], cadence_metadata['version'],
                                cadence_metadata['release']))
    version_fact = {'value': cadence_version, 'status': comparison['status'], **cadence_source}
    if comparison['conflicts']:
        version_fact.update(value='', note='Deployment asset filename and cadence.yaml disagree.',
                            alternatives=[
                                {'value': filename_version, **asset_source},
                                {'value': cadence_version, **cadence_source},
                            ])
    facts = {
        'software.order_number': {'value': filename_metadata['order_number'],
                                  'status': provenance_status, **asset_source},
        'software.version': version_fact,
    }
    return {
        'source': source,
        'path': str(path),
        'sha256': package_sha256,
        'asset': {**filename_metadata, 'path': asset_path, 'sha256': asset_sha256},
        'cadence': cadence_metadata,
        'comparison': comparison,
        'facts': facts,
    }


def resource_urls(resources, source):
    candidates = []
    for item in resources:
        spec = item.get('spec', {})
        name = item.get('metadata', {}).get('name', '')
        kind = item.get('kind')
        if kind == 'Route':
            host, path = spec.get('host'), spec.get('path', '/')
            if host:
                conditions = [c for i in item.get('status', {}).get('ingress', []) for c in i.get('conditions', [])
                              if c.get('type') == 'Admitted']
                admitted = any(c.get('status') == 'True' for c in conditions)
                rejected = any(c.get('status') == 'False' for c in conditions)
                candidates.append({'component': name, 'url': ('https' if spec.get('tls') else 'http') + '://' + host + path,
                                   'wildcard_policy': spec.get('wildcardPolicy', 'None'),
                                   'admission_status': 'admitted' if admitted else 'rejected' if rejected else 'unknown',
                                   'admission_conditions': [{k: c[k] for k in ('status', 'reason', 'message') if k in c} for c in conditions],
                                   'source': source, 'status': 'observed' if admitted else 'review',
                                   'note': '' if admitted else 'Configured route; admission or availability was not confirmed.'})
        elif kind == 'Ingress':
            tls = {h for t in spec.get('tls', []) for h in t.get('hosts', [])}
            for rule in spec.get('rules', []):
                host = rule.get('host')
                for path in rule.get('http', {}).get('paths', []):
                    if host:
                        candidates.append({'component': name, 'url': ('https' if host in tls else 'http') + '://' + host + path.get('path', '/'),
                                           'source': source, 'status': 'observed', 'note': ''})
    # Only explicit application paths enter the application table; API endpoints
    # remain in the source inventory. No path is constructed from a component name.
    return [c for c in candidates if urlsplit(c['url']).path.lower().rstrip('/') in APP_PATHS
            or urlsplit(c['url']).path.startswith('/SAS')]


def httpproxy_urls(resources, base_url, source):
    """Build URL candidates from explicit runtime HTTPProxy paths.

    The host is accepted only from the collected ``SAS_SERVICES_URL`` value.
    HTTPProxy names and service names are never converted into hostnames.
    ``ingressClassName`` is retained as configuration evidence and does not
    establish that Contour is active.
    """
    try:
        parsed = urlsplit(str(base_url or '').strip())
    except ValueError:
        return []
    if parsed.scheme not in {'http', 'https'} or not parsed.netloc or parsed.path not in {'', '/'}:
        return []
    base = parsed.scheme + '://' + parsed.netloc
    candidates = []
    for item in resources:
        if item.get('kind') != 'HTTPProxy':
            continue
        metadata = item.get('metadata', {})
        spec = item.get('spec', {})
        status = item.get('status', {})
        current_status = str(status.get('currentStatus', '')).casefold()
        valid = any(c.get('type') == 'Valid' and str(c.get('status', '')).casefold() == 'true'
                    for c in status.get('conditions', []) if isinstance(c, dict))
        proxy_status = 'observed' if valid or current_status == 'valid' else 'review'
        note = '' if proxy_status == 'observed' else 'HTTPProxy path was collected; route availability was not confirmed.'
        for route in spec.get('routes', []):
            for condition in route.get('conditions', []):
                prefix = condition.get('prefix')
                if not isinstance(prefix, str) or not prefix.startswith('/'):
                    continue
                path = '/' + prefix.strip('/') if prefix.strip('/') else '/'
                candidates.append({'component': metadata.get('name', ''),
                                   'url': base + path,
                                   'source': source,
                                   'status': proxy_status,
                                   'note': note,
                                   'http_proxy_ingress_class': spec.get('ingressClassName', '')})
    return [c for c in candidates if urlsplit(c['url']).path.lower().rstrip('/') in APP_PATHS
            or urlsplit(c['url']).path.startswith('/SAS')]


def merge_urls(extracted, candidates):
    facts = extracted.setdefault('facts', {})
    additional = extracted.setdefault('additional_urls', [])
    for candidate in candidates:
        reason = url_exclusion_reason(candidate)
        audit = {**candidate, **({'exclusion_reason': reason} if reason else {})}
        if audit not in extracted.setdefault('url_candidates', []):
            extracted['url_candidates'].append(audit)
        if reason:
            continue
        path = urlsplit(candidate['url']).path.lower().rstrip('/')
        key = APP_PATHS.get(path)
        if key:
            key = 'urls.' + key
            existing = facts.get(key)
            if existing and origin(existing.get('content_origin')) in GENERATED and origin(candidate.get('content_origin')) not in GENERATED:
                existing = None
            elif existing and origin(existing.get('content_origin')) not in GENERATED and origin(candidate.get('content_origin')) in GENERATED:
                continue
            if not existing:
                facts[key] = {'value': candidate['url'], 'source': candidate['source'],
                              'status': candidate['status'], 'note': candidate['note']}
                if candidate.get('content_origin'):
                    facts[key]['content_origin'] = origin(candidate['content_origin'])
            elif candidate['url'] not in existing['value'].splitlines():
                existing['value'] += '\n' + candidate['url']
                existing['status'] = 'review'
                existing['note'] = 'Multiple URLs were found. Confirm the applicable URL; no candidate was silently discarded.'
                existing['source'] += '; ' + candidate['source']
        else:
            same_component = [c for c in additional if candidate.get('component') and c.get('component') == candidate['component']]
            if origin(candidate.get('content_origin')) in GENERATED:
                if any(origin(c.get('content_origin')) not in GENERATED for c in same_component):
                    continue
            else:
                additional[:] = [c for c in additional if c not in same_component or origin(c.get('content_origin')) not in GENERATED]
            if not any(c['url'] == candidate['url'] for c in additional):
                additional.append(candidate)


def license_facts(raw, source):
    if len(raw) > MAX_LICENSE_BYTES:
        raise ValueError('Licence JWT exceeds the read limit.')
    try:
        parts = raw.decode('utf-8').strip().split('.')
    except UnicodeDecodeError:
        raise ValueError('Expected a UTF-8 JWT licence.') from None
    if len(parts) != 3:
        raise ValueError('Expected a JWT licence.')
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate licence payload key.')
            result[key] = value
        return result
    try:
        payload = json.loads(base64.b64decode(parts[1] + '=' * (-len(parts[1]) % 4), altchars=b'-_', validate=True), object_pairs_hook=unique_pairs)['license_payload']
    except (ValueError, KeyError, TypeError):
        raise ValueError('Licence JWT payload is invalid.') from None
    if not isinstance(payload, dict) or not isinstance(payload.get('setinit', ''), str):
        raise ValueError('Licence JWT payload has an unsupported structure.')
    setinit = payload.get('setinit', '')
    holder = re.search(r"SITEINFO\s+NAME\s*=\s*'((?:[^']|'')*)'", setinit, re.I)
    products = re.findall(r'\b(PRODNUM\d+)\s*=\s*([^;]+);', setinit)
    result = {'source': source, 'order': str(payload.get('orderNumber', '')),
              'site': str(payload.get('siteNumber', '')), 'holder': holder[1].replace("''", "'") if holder else '',
              'products': [' '.join(name.strip().strip("'").split()) + ' (' + code + ')' for code, name in products]}
    result['signature_verified'] = False
    result['entitlement_verified'] = False
    result['verification'] = 'Decoded supplied payload only; signature and entitlement were not verified.'
    result['facts'] = {}
    # The licence holder is retained as licence metadata.  It is not an
    # independently validated engagement customer and must not populate the
    # report's customer field.
    for key, value, detail in [('software.order_number', result['order'], 'license_payload.orderNumber'),
                                ('software.products', '\n'.join(result['products']), 'license_payload.setinit / PRODNUM entries')]:
        if value:
            result['facts'][key] = {'value': redact(value), 'source': source + ' / ' + detail,
                                    'status': 'observed', 'note': ''}
    return result


def mount_description(spec, mount):
    volume = next((v for v in spec.get('volumes', []) if v.get('name') == mount.get('name')), {})
    backend = next((key for key in ('emptyDir', 'hostPath', 'persistentVolumeClaim', 'ephemeral', 'nfs') if key in volume), None)
    if backend is None:
        return ''
    detail = volume[backend].get('path') or volume[backend].get('claimName') or ''
    return mount.get('mountPath', '') + ' → ' + backend + (' (' + detail + ')' if detail else '')


def storage_facts(resources, source):
    work, cache = set(), set()
    work_review = cache_review = False
    for item in resources:
        kind, name = item.get('kind'), item.get('metadata', {}).get('name', '')
        if kind == 'PodTemplate' and name in {'sas-compute-job-config', 'sas-batch-pod-template', 'sas-connect-pod-template'}:
            spec = item.get('template', {}).get('spec', {})
            for container in spec.get('containers', [])[:1]:
                mounts = container.get('volumeMounts', [])
                selected = [m for m in mounts if m.get('name') == 'saswork'] or [m for m in mounts if m.get('name') == 'viya']
                for mount in selected:
                    description = mount_description(spec, mount)
                    if description:
                        work.add(name + ': ' + description)
                        work_review |= mount.get('name') == 'viya'
        if kind == 'CASDeployment':
            spec = item.get('spec', {}).get('controllerTemplate', {}).get('spec', {})
            for container in spec.get('containers', [])[:1]:
                env = [e for e in container.get('env', []) if e.get('name') == 'CASENV_CAS_DISK_CACHE']
                directory = env[0].get('value') if env else None
                if env and not directory:
                    cache_review = True
                    continue
                for mount in container.get('volumeMounts', []):
                    if (directory and mount.get('mountPath') == directory) or (not directory and mount.get('name') == 'cas-default-cache-volume'):
                        description = mount_description(spec, mount)
                        if description:
                            cache.add(description)
                            cache_review |= not bool(directory)
    result = {}
    if work:
        result['deployment.sas_work'] = {'value': '\n'.join(sorted(work)), 'source': source, 'status': 'review' if work_review else 'observed',
            'note': 'Collected programming volume; the effective session WORK path was not measured.' if work_review else ''}
    if cache:
        result['deployment.cas_disk_cache'] = {'value': '\n'.join(sorted(cache)), 'source': source,
            'status': 'review' if cache_review else 'observed',
            'note': 'Declared CAS cache volume. The effective CAS_DISK_CACHE setting was not measured.' if cache_review else ''}
    return result


def inspect_projects(path):
    """Keep every rendered project/namespace separate; site.yaml is configuration, not execution proof."""
    projects = []
    with ZipFile(path) as archive:
        validated_project_members(archive)
        names = set(archive.namelist())
        roots = sorted(n[:-len('site.yaml')] for n in names if (n == 'site.yaml' or n.endswith('/site.yaml'))
                       and n[:-len('site.yaml')] + 'kustomization.yaml' in names)
        if len(roots) > 100:
            raise ValueError('Project ZIP contains too many independent project roots.')
        for root in roots:
            raw_config = _project_read(archive, root + 'kustomization.yaml')
            config = _yaml_mapping(raw_config)
            resources = [d for d in _yaml_documents(_project_read(archive, root + 'site.yaml')) if isinstance(d, dict)]
            source = Path(path).name + '!' + root + 'site.yaml'
            namespace = config.get('namespace', '')
            if not isinstance(namespace, str):
                raise ValueError('Project namespace must be text.')
            item = {'source': Path(path).name + '!' + root, 'namespace': namespace, 'facts': {},
                    'kustomization': {'text': redact(raw_config.decode('utf-8')),
                                      'source': Path(path).name + '!' + root + 'kustomization.yaml',
                                      'status': 'review', 'note': 'Rendered project configuration; deployment execution was not verified.'}}
            item['resource_namespaces'] = sorted({str(resource.get('metadata', {}).get('namespace'))
                                                  for resource in resources if isinstance(resource.get('metadata'), dict)
                                                  and resource['metadata'].get('namespace')})
            item['facts']['deployment.namespace'] = {'value': namespace, 'source': item['kustomization']['source'], 'status': 'observed', 'note': ''}
            item['facts'].update(storage_facts(resources, source))
            merge_urls(item, resource_urls(resources, source))
            for resource in resources:
                if resource.get('kind') != 'Secret':
                    continue
                # Decode only the installation configuration, and export only
                # the LDAP field allowlist. Never serialize passwords/secrets.
                text = resource.get('stringData', {}).get('SITEDEFAULT_CONF')
                if text is None and resource.get('data', {}).get('SITEDEFAULT_CONF'):
                    try:
                        text = base64.b64decode(resource['data']['SITEDEFAULT_CONF'], validate=True).decode('utf-8')
                    except (ValueError, UnicodeDecodeError):
                        raise ValueError('Project installation configuration is invalid.') from None
                if not text:
                    continue
                settings = _yaml_mapping(text)
                application = settings.get('config', {}).get('application', {})
                if not isinstance(application, dict):
                    continue
                connection = application.get('sas.identities.providers.ldap.connection', {})
                selected = {
                    'identity.ldap.host': connection.get('host'),
                    'identity.ldap.port': connection.get('port'),
                    'identity.ldap.bind_user_dn': connection.get('userDN'),
                    'identity.ldap.users_base_dn': application.get('sas.identities.providers.ldap.user', {}).get('baseDN'),
                    'identity.ldap.groups_base_dn': application.get('sas.identities.providers.ldap.group', {}).get('baseDN'),
                }
                url = connection.get('url', '')
                if url.startswith(('ldap://', 'ldaps://')):
                    selected['identity.ldap.protocol'] = 'LDAPS' if url.startswith('ldaps://') else 'LDAP'
                for key, value in selected.items():
                    if value is not None and str(value).strip():
                        projected = redact(str(value))
                        record = {'value': projected,
                                  'source': source + ' / ' + resource.get('metadata', {}).get('name', '') + ' / SITEDEFAULT_CONF',
                                  'status': 'review', 'note': 'Deployment configuration; effective runtime setting was not verified.'}
                        if key == 'identity.ldap.bind_user_dn' and projected.strip() == '[REDACTED]':
                            record.update(status='source_redacted', source_redacted=True,
                                          note='The authorised source already redacted this value.')
                        item['facts'][key] = record
                if selected.get('identity.ldap.host'):
                    ldap_source = source + ' / ' + resource.get('metadata', {}).get('name', '') + ' / SITEDEFAULT_CONF'
                    item['facts']['identity.provider'] = {'value': 'LDAP', 'source': ldap_source,
                                                         'status': 'observed', 'note': ''}
                    item['facts']['identity.authentication_methods'] = {'value': 'LDAP', 'source': ldap_source,
                                                                         'status': 'observed', 'note': ''}
            cadence_name = root + 'sas-bases/.orchestration/cadence.yaml'
            if cadence_name in names:
                cadence = _yaml_mapping(_project_read(archive, cadence_name)).get('spec', {})
                item['facts']['software.version'] = {'value': ' '.join(str(cadence[k]) for k in ('name', 'version', 'release') if k in cadence),
                                                     'source': Path(path).name + '!' + cadence_name, 'status': 'observed', 'note': ''}
            licence_names = [root + 'license.jwt', root + 'site-config/license/license.jwt'] + sorted(n for n in names if n.startswith(root) and n.endswith('_license.jwt'))
            item['licenses'] = []
            for name in dict.fromkeys(licence_names):
                if name in names and not any(other != root and other.startswith(root) and name.startswith(other) for other in roots):
                    raw_license = _project_read(archive, name, MAX_LICENSE_BYTES)
                    licence = license_facts(raw_license, Path(path).name + '!' + name)
                    licence.update(source_path=Path(path).name + '!' + name,
                                   source_sha256=hashlib.sha256(raw_license).hexdigest(),
                                   source_size=len(raw_license))
                    item['licenses'].append(licence)
            if item['licenses']:
                # Preserve the existing CLI primary reader contract, while
                # exposing every supplied payload for explicit web validation.
                item['license'] = item['licenses'][0]
                item['facts'].update(item['license']['facts'])
            projects.append(item)
    return projects


def audit_url_text(text, source, context):
    """Inventory literal application-URL candidates without promoting examples to facts."""
    found = []
    for url in set(re.findall(r'https?://[^\s<>"\'\\]+', text)):
        url = url.rstrip('),;]}.')
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        if parts.username or parts.password or parts.query or parts.fragment:
            continue
        if not (parts.path.startswith('/SAS') or any(k in (parts.hostname or '').lower() for k in ('grafana', 'opensearch'))):
            continue
        found.append({'url': url, 'source': source, 'context': context,
                      'status': 'Candidate only; configuration examples and documentation require validation.'})
    return found


def audit_all_url_sources(folder, projects):
    """Read text members of every supplied archive; keep unowned candidates unverified."""
    from .archive import Archive
    extensions = {'.yaml', '.yml', '.json', '.html', '.htm', '.txt', '.md', '.conf', '.ini', '.sh', '.log'}
    candidates, scans = [], []
    def inspect(raw, name, context):
        scans.append(name)
        candidates.extend(audit_url_text(raw.decode(errors='replace'), name, context))
    for file in sorted(Path(folder).iterdir()):
        if not file.is_file():
            continue
        if file.suffix == '.zip':
            with ZipFile(file) as archive:
                for member in validated_project_members(archive):
                    if Path(member.filename).suffix.lower() not in extensions or member.is_dir():
                        continue
                    source = file.name + '!' + member.filename
                    owner = next((p['namespace'] for p in projects if source.startswith(p['source'])), 'Unverified source ownership')
                    inspect(_project_read(archive, member.filename), source, owner)
        elif file.suffix == '.tgz':
            archive = Archive(file)
            try:
                for name in archive.members:
                    if Path(name).suffix.lower() in extensions:
                        inspect(archive.read(name).encode(), file.name + '!' + name, 'Collected cluster; candidate namespace requires verification')
            finally:
                archive.close()
        elif file.suffix.lower() in extensions:
            inspect(file.read_bytes(), file.name, 'Verify against the source namespace/site')
    return {'scanned_text_members': scans, 'candidates': sorted(candidates, key=lambda c: (c['source'], c['url']))}
