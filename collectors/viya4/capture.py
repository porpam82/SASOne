"""Offline-safe projections of read-only CLI responses for the SASOne importer."""

import base64
import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import stat
import subprocess
import sys
import tarfile
import tempfile
import zipfile

LIMIT = 16 * 1024 * 1024
TOTAL = 200 * 1024 * 1024
ID = r'[A-Za-z0-9][A-Za-z0-9._-]{0,252}'
PATH = r'/[A-Za-z0-9_./ -]{0,1023}'
UNSAFE = re.compile(
    r'-----BEGIN|eyJ[A-Za-z0-9_-]+\.|\{sas00\d\}|(?:password|passwd|secret|token|private.key|authorization)\s*[:=]',
    re.I,
)


def scalar(value, pattern=ID):
    return (
        value if isinstance(value, str) and re.fullmatch(pattern, value) and not UNSAFE.search(value) else ''
    )


def encoded(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')) + '\n').encode()


def safe_path(raw):
    path = Path(raw).absolute()
    if '..' in path.parts or any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError('Unsafe source path.')
    return path


def local_bytes(path):
    path = safe_path(path)
    directory = os.open('/', os.O_RDONLY | os.O_DIRECTORY)
    try:
        for component in path.parts[1:-1]:
            child = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            os.close(directory)
            directory = child
        fd = os.open(path.name, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW, dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_size > LIMIT:
            raise ValueError('Unsupported local source.')
        raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            raise ValueError('Oversized source.')
        return raw


def items(value):
    if not isinstance(value, list) or len(value) > 5000 or any(not isinstance(i, dict) for i in value):
        raise ValueError('Invalid or oversized inventory.')
    return value


def storage(spec):
    result = {'volumes': [], 'containers': []}
    for v in items(spec.get('volumes', [])):
        volume = {'name': scalar(v.get('name'))}
        for kind in ('emptyDir', 'ephemeral', 'hostPath', 'persistentVolumeClaim', 'nfs'):
            if isinstance(v.get(kind), dict):
                volume[kind] = {
                    k: scalar(v[kind][k], PATH if k == 'path' else ID)
                    for k in ('path', 'claimName')
                    if k in v[kind]
                }
        result['volumes'].append(volume)
    for c in items(spec.get('containers', [])):
        result['containers'].append(
            {
                'name': scalar(c.get('name')),
                'volumeMounts': [
                    {'name': scalar(m.get('name')), 'mountPath': scalar(m.get('mountPath'), PATH)}
                    for m in items(c.get('volumeMounts', []))
                ],
                'env': [
                    {'name': 'CASENV_CAS_DISK_CACHE', 'value': scalar(e.get('value'), PATH)}
                    for e in items(c.get('env', []))
                    if e.get('name') == 'CASENV_CAS_DISK_CACHE'
                ],
            }
        )
    return result


def project_resource(kind, item):
    meta = item.get('metadata', {})
    labels = meta.get('labels', {})
    annotations = meta.get('annotations', {})
    result = {'metadata': {k: scalar(meta[k]) for k in ('name', 'namespace', 'uid') if k in meta}}
    allowed = {
        'topology.kubernetes.io/zone',
        'failure-domain.beta.kubernetes.io/zone',
        'sas.com/component-name',
        'workload.sas.com/class',
        'sas.com/tls-mode',
    }
    result['metadata']['labels'] = {
        k: scalar(v)
        for k, v in labels.items()
        if k in allowed or re.fullmatch(r'node-role\.kubernetes\.io/[a-z0-9-]+', k)
    }
    result['metadata']['annotations'] = {k: scalar(v) for k, v in annotations.items() if k in allowed}
    spec = item.get('spec', {})
    if kind == 'nodes':
        provider = scalar(spec.get('providerID'), r'(?:aws|azure|gce)://[A-Za-z0-9/_.:-]+')
        result.update(
            spec={'providerID': provider},
            status={
                'conditions': [
                    {'type': 'Ready', 'status': c['status']}
                    for c in items(item.get('status', {}).get('conditions', []))
                    if c.get('type') == 'Ready' and c.get('status') in ('True', 'False', 'Unknown')
                ]
            },
        )
    elif kind == 'routes':
        result['spec'] = {
            'host': scalar(spec.get('host')),
            'path': scalar(spec.get('path'), PATH),
            'to': {'name': scalar(spec.get('to', {}).get('name'))},
        }
        if spec.get('tls'):
            result['spec']['tls'] = {'termination': scalar(spec['tls'].get('termination'))}
    elif kind == 'ingresses':
        result['spec'] = {
            'tls': [{'hosts': [scalar(h) for h in t.get('hosts', [])]} for t in items(spec.get('tls', []))],
            'rules': [
                {
                    'host': scalar(r.get('host')),
                    'http': {
                        'paths': [
                            {
                                'path': scalar(p.get('path'), PATH),
                                'backend': {
                                    'service': {
                                        'name': scalar(p.get('backend', {}).get('service', {}).get('name'))
                                    }
                                },
                            }
                            for p in items(r.get('http', {}).get('paths', []))
                        ]
                    },
                }
                for r in items(spec.get('rules', []))
            ],
        }
    elif kind == 'pods':
        result['spec'] = storage(spec)
    elif kind == 'podtemplates':
        result['template'] = {'spec': storage(item.get('template', {}).get('spec', {}))}
    elif kind == 'casdeployments':
        result['spec'] = {
            'controllerTemplate': {'spec': storage(spec.get('controllerTemplate', {}).get('spec', {}))}
        }
    return result


def license_metadata(raw):
    if len(raw) > 1024 * 1024:
        raise ValueError('Licence exceeds the metadata size limit.')
    parts = raw.decode().strip().split('.')
    if len(parts) != 3:
        raise ValueError('Invalid licence.')
    payload = json.loads(
        base64.b64decode(parts[1] + '=' * (-len(parts[1]) % 4), altchars=b'-_', validate=True)
    )['license_payload']
    clean = {k: scalar(str(payload[k])) for k in ('orderNumber', 'siteNumber') if k in payload}
    clean['setinit'] = setinit_metadata(payload.get('setinit', ''))
    # The existing importer accepts an unsigned, explicitly unverified metadata projection.
    middle = base64.urlsafe_b64encode(encoded({'license_payload': clean})).rstrip(b'=')
    return b'eyJhbGciOiJub25lIn0.' + middle + b'.\n'


def setinit_metadata(text):
    patterns = (
        r"\bPRODNUM[0-9]+\s*=\s*'[A-Za-z0-9 ,.+()/_-]{1,140}'\s*;",
        r"\bSITEINFO\s+NAME\s*=\s*'[A-Za-z0-9 .&_-]{1,140}'",
        r"^[ \t]*Site number:[ \t]*[0-9]{1,25}[ \t]*$",
        r"^[ \t]*Site name:[ \t]*'[A-Za-z0-9 .&_-]{1,140}'\.[ \t]*$",
        r"^[ \t]*---[A-Za-z0-9 .&/()_-]{1,140}[ \t]+[0-9]{2}[A-Z]{3}[0-9]{4}\b",
    )
    return '\n'.join(m[0].strip() for m in re.finditer('|'.join(patterns), text, re.I | re.M))


def config_namespace(raw):
    # Read only a top-level namespace scalar. Never load arbitrary YAML tags or
    # preserve secret generators, literal values, components or patches.
    match = re.findall(rb"^namespace:[ \t]*['\"]?([a-z0-9][a-z0-9-]{0,62})['\"]?[ \t]*(?:#.*)?$", raw, re.M)
    if len(match) != 1:
        raise ValueError('Namespace not uniquely evidenced.')
    return match[0].decode()


def project_zip(raw):
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(raw)) as z, zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as safe:
        names = set()
        size = 0
        if len(z.infolist()) > 10000:
            raise ValueError('Too many project entries.')
        for member in sorted(z.infolist(), key=lambda m: m.filename):
            name = member.orig_filename
            size += member.file_size
            path = PurePosixPath(name)
            mode = (member.external_attr >> 16) & 0o170000
            if (
                not name
                or len(name) > 1024
                or len(path.parts) > 32
                or re.match(r'^[A-Za-z]:', name)
                or not path.parts
                or path.as_posix() != name.rstrip('/')
                or path.is_absolute()
                or '..' in path.parts
                or '\\' in name
                or path.as_posix() in names
                or any(ord(c) < 32 for c in name)
                or mode not in (0, stat.S_IFDIR, stat.S_IFREG)
                or size > TOTAL
                or member.file_size > LIMIT
                or member.flag_bits & 1
            ):
                raise ValueError('Unsafe project archive.')
            names.add(path.as_posix())
            if path.name == 'kustomization.yaml':
                content = ('namespace: ' + config_namespace(z.read(member)) + '\n').encode()
            elif path.name == 'site.yaml':
                # Keep only observed kind/name/namespace, using a safe YAML parser.
                import yaml

                docs = []
                raw_yaml = z.read(member)
                try:
                    depth = 0
                    for n, event in enumerate(yaml.parse(raw_yaml, Loader=yaml.SafeLoader)):
                        if isinstance(event, (yaml.MappingStartEvent, yaml.SequenceStartEvent)):
                            depth += 1
                        if isinstance(event, (yaml.MappingEndEvent, yaml.SequenceEndEvent)):
                            depth -= 1
                        if isinstance(event, yaml.AliasEvent) or n > 50000 or depth > 40:
                            raise ValueError('Project YAML exceeds projection limits.')
                    documents = list(yaml.safe_load_all(raw_yaml))
                except yaml.YAMLError:
                    raise ValueError('Invalid project YAML.') from None
                for obj in documents:
                    if isinstance(obj, dict) and scalar(obj.get('kind')) and obj['kind'] != 'Secret':
                        meta = obj.get('metadata', {})
                        docs.append(
                            {
                                'kind': obj['kind'],
                                'metadata': {k: scalar(meta[k]) for k in ('name', 'namespace') if k in meta},
                            }
                        )
                content = b'---\n'.join(encoded(doc) for doc in docs)
            elif path.name == 'license.jwt' or path.name.endswith('_license.jwt'):
                content = license_metadata(z.read(member))
            else:
                continue
            safe.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), content)
        if not any(
            PurePosixPath(n).name == 'kustomization.yaml'
            and str(PurePosixPath(n).with_name('site.yaml')) in names
            for n in names
        ):
            raise ValueError('Missing paired project files.')
    return out.getvalue()


def ark_pair(html_raw, data_raw, namespace):
    from html.parser import HTMLParser
    from html import escape

    class Overview(HTMLParser):
        def __init__(self):
            super().__init__()
            self.in_title = False
            self.title = []

        def handle_starttag(self, tag, attrs):
            self.in_title = tag == 'title'

        def handle_endtag(self, tag):
            if tag == 'title':
                self.in_title = False

        def handle_data(self, data):
            if self.in_title:
                self.title.append(data)

    overview = Overview()
    overview.feed(html_raw.decode())
    title = ''.join(overview.title).strip()
    if not title.startswith('Viya Deployment Report'):
        raise ValueError('Unrecognized ARK report.')
    value = json.loads(data_raw)
    cluster = value['kubernetes']
    if cluster.get('namespace') != namespace:
        raise ValueError('ARK scope mismatch.')
    date = scalar(value.get('_gathered'), r'[0-9T: .Z+-]{1,48}')
    html_date = scalar(title.removeprefix('Viya Deployment Report').strip(' -'), r'[0-9T: .Z+-]{1,48}')
    header = 'Viya Deployment Report' + (' - ' + escape(html_date) if html_date else '')
    out = {
        'namespace': namespace,
        'cadenceInfo': scalar(cluster.get('cadenceInfo'), r'[A-Za-z0-9 ._-]{1,80}'),
        'versions': {
            k: {'gitVersion': scalar(v.get('gitVersion'))}
            for k, v in cluster.get('versions', {}).items()
            if k in ('serverVersion', 'clientVersion') and isinstance(v, dict)
        },
    }
    return (
        '<!doctype html><html><head><title>'
        + header
        + '</title></head><body><h1>'
        + header
        + '</h1></body></html>'
    ).encode(), encoded({'_gathered': date, 'kubernetes': out})


class Capture:
    def __init__(self, root, cli, namespace, context):
        self.root = root
        self.ns = namespace
        self.cli = [cli] + (['--context=' + context] if context else []) + ['--request-timeout=20s']
        self.status = {}
        self.total = 0

    def put(self, path, raw, status='completed'):
        if len(raw) > LIMIT or self.total + len(raw) > TOTAL or len(self.status) >= 10000:
            raise ValueError('Collection bound exceeded.')
        dest = self.root / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open('xb') as f:
            f.write(raw)
        self.total += len(raw)
        self.status[path] = status

    def command(self, *args):
        def limit_output():
            resource.setrlimit(resource.RLIMIT_FSIZE, (LIMIT, LIMIT))

        with tempfile.TemporaryFile(dir=self.root.parent) as output, tempfile.TemporaryFile(
            dir=self.root.parent
        ) as error:
            try:
                result = subprocess.run(
                    self.cli + list(args),
                    stdout=output,
                    stderr=error,
                    stdin=subprocess.DEVNULL,
                    timeout=30,
                    preexec_fn=limit_output,
                )
            except subprocess.TimeoutExpired:
                return None, 'inaccessible'
            if result.returncode:
                error.seek(0)
                return None, 'missing' if b'notfound' in error.read(2048).lower() else 'inaccessible'
            if output.tell() >= LIMIT:
                return None, 'partial'
            output.seek(0)
            return output.read(), 'completed'

    def cluster(self):
        ns = self.ns
        version, state = self.command('version', '-o', 'json')
        key = 'versions/kubernetes.txt'
        self.status[key] = state
        if version:
            try:
                doc = json.loads(version)
                versions = {
                    k: {'gitVersion': scalar(v.get('gitVersion'))}
                    for k, v in doc.items()
                    if k in ('serverVersion', 'clientVersion') and isinstance(v, dict)
                }
                if scalar(doc.get('openshiftVersion')):
                    versions['openshiftVersion'] = doc['openshiftVersion']
                self.put(key, encoded(versions), 'completed' if versions.get('serverVersion') else 'partial')
            except (ValueError, AttributeError):
                self.status[key] = 'partial'
        # Kustomize normally adds a content hash to this ConfigMap name. Request
        # names only; never export the data of unrelated ConfigMaps or Secrets.
        raw_names, state = self.command('-n', ns, 'get', 'configmaps', '-o', 'name')
        candidates = sorted(
            {
                line.split('/', 1)[-1]
                for line in (raw_names or b'').decode(errors='replace').splitlines()
                if re.fullmatch(r'configmap/sas-deployment-metadata(?:-[a-z0-9-]+)?', line)
            }
        )
        if len(candidates) <= 1:
            cm = candidates[0] if candidates else 'sas-deployment-metadata'
            info, state = self.command('-n', ns, 'get', 'configmap', cm, '-o', 'json')
            try:
                meta = json.loads(info).get('data', {}) if info else {}
                if not isinstance(meta, dict):
                    raise ValueError()
            except (ValueError, AttributeError):
                meta = {}
                state = 'partial'
        else:
            meta = {}
            state = 'partial'
        display = scalar(meta.get('SAS_CADENCE_DISPLAY_NAME'), r'[A-Za-z0-9][A-Za-z0-9 ._-]{0,100}')
        release = scalar(meta.get('SAS_CADENCE_RELEASE'))
        version_name = scalar(meta.get('SAS_CADENCE_VERSION'))
        cadence = ' '.join(filter(None, (display, version_name if version_name not in display else '')))
        if release and cadence:
            cadence += ' RELEASE ' + release
        for suffix, value in [('cadence', cadence), ('order', scalar(meta.get('SAS_ORDER_NUMBER')))]:
            key = f'versions/{ns}_{suffix}.txt'
            if value:
                self.put(key, (value + '\n').encode())
            else:
                self.status[key] = 'missing' if state == 'completed' else state
        for kind in (
            'namespaces',
            'nodes',
            'routes',
            'ingresses',
            'podtemplates',
            'pods',
            'casdeployments',
            'deployments',
            'serviceaccounts',
        ):
            clusterwide = kind in ('namespaces', 'nodes')
            scope = 'clusterwide' if clusterwide else ns
            key = f'kubernetes/{scope}/json/{kind}.json'
            resource_name = {
                'routes': 'routes.route.openshift.io',
                'casdeployments': 'casdeployments.viya.sas.com',
            }.get(kind, kind)
            args = [] if clusterwide else ['-n', ns]
            raw, state = self.command(*args, 'get', resource_name, '-o', 'json')
            self.status[key] = state
            if raw is not None:
                try:
                    projected = [
                        project_resource(kind, i)
                        for i in items(json.loads(raw)['items'])
                        if (kind != 'namespaces' or i.get('metadata', {}).get('name') == ns)
                        and (clusterwide or i.get('metadata', {}).get('namespace', ns) == ns)
                    ]
                    self.put(key, encoded({'items': projected}))
                except (KeyError, ValueError, TypeError, AttributeError):
                    self.status[key] = 'partial'
        path = f'kubernetes/{ns}/exec/sas-bootstrap-config_kv_read.txt'
        records, states = [], []
        for prop in (
            'connection/host',
            'connection/port',
            'connection/userDN',
            'user/baseDN',
            'group/baseDN',
        ):
            key = 'config/identities/sas.identities.providers.ldap.' + prop
            raw, state = self.command(
                '-n',
                ns,
                'exec',
                'sas-consul-server-0',
                '-c',
                'sas-consul-server',
                '--',
                '/opt/sas/viya/home/bin/sas-bootstrap-config',
                'kv',
                'read',
                key,
            )
            if raw is not None:
                val = raw.decode(errors='replace').strip()
                # Binding identities can be DNs, UPNs or already redacted.
                # Preserve the actual single-line value returned by the named key.
                pattern = r'[^\x00-\x1f\x7f]{1,1024}'
                if prop.endswith('/host'):
                    pattern = ID
                elif prop.endswith('/port'):
                    pattern = r'[0-9]{1,5}'
                val = scalar(val, pattern)
                if val:
                    records.append(key + '=' + val)
                else:
                    state = 'partial'
            states.append(state)
        if records:
            self.put(
                path, ('\n'.join(records) + '\n').encode(), 'completed' if len(records) == 5 else 'partial'
            )
        else:
            self.status[path] = states[0] if len(set(states)) == 1 else 'partial'
        report = ['Namespace: ' + ns]
        routes = self.root / f'kubernetes/{ns}/json/routes.json'
        if routes.is_file():
            modes = {
                r['metadata']['annotations'].get('sas.com/tls-mode')
                for r in json.loads(routes.read_bytes())['items']
            }
            modes.discard(None)
            if len(modes) == 1:
                report.append('TLS Mode: ' + modes.pop())
        self.put(f'reports/kviya-report_{ns}.txt', ('\n'.join(report) + '\n').encode(), 'partial')

    def licence_order(self):
        # The cluster metadata does not always contain the commercial order.
        # Only backfill from one unambiguous order in the selected deployment.
        key = f'versions/{self.ns}_order.txt'
        if self.status.get(key) == 'completed':
            return
        config = self.root / 'assets/kustomization.yaml'
        if not config.is_file() or config_namespace(config.read_bytes()) != self.ns:
            return
        orders = set()
        for name, state in self.status.items():
            if name.startswith('assets/') and name.endswith('license.jwt') and state == 'completed':
                token = (self.root / name).read_bytes().split(b'.')[1]
                claims = json.loads(base64.urlsafe_b64decode(token + b'=' * (-len(token) % 4)))
                order = claims['license_payload'].get('orderNumber')
                if order:
                    orders.add(order)
        if len(orders) == 1:
            self.put(key, (orders.pop() + '\n').encode())
        elif orders:
            self.status[key] = 'partial'

    def optional(self, deployment, project, ark, setinit):
        def save(key, read):
            try:
                self.put(key, read())
            except FileNotFoundError:
                self.status[key] = 'missing'
            except PermissionError:
                self.status[key] = 'inaccessible'
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                ImportError,
                zipfile.BadZipFile,
            ):
                self.status[key] = 'partial'

        log = '.get-k8s-info/get-k8s-info.log'
        try:
            directory = safe_path(deployment) if deployment else None
        except ValueError:
            directory = None
            self.status['assets/deployment-directory'] = 'inaccessible'
        if directory and directory.is_dir():
            self.put(
                log,
                ('DEPLOYPATH: ' + str(directory) + '\n').encode() if scalar(str(directory), PATH) else b'',
            )
            save(
                'assets/kustomization.yaml',
                lambda: (
                    'namespace: ' + config_namespace(local_bytes(directory / 'kustomization.yaml')) + '\n'
                ).encode(),
            )
            seen = 0
            found_license = False
            for folder, dirs, files in os.walk(directory, followlinks=False):
                seen += len(files) + len(dirs)
                if seen > 20000:
                    self.status['assets/licence-discovery'] = 'partial'
                    break
                dirs[:] = sorted(n for n in dirs if scalar(n) and not (Path(folder) / n).is_symlink())
                for name in sorted(files):
                    if (name == 'license.jwt' or name.endswith('_license.jwt')) and scalar(name):
                        source = Path(folder) / name
                        found_license = True
                        save(
                            'assets/' + source.relative_to(directory).as_posix(),
                            lambda: license_metadata(local_bytes(source)),
                        )
            if not found_license:
                self.status['assets/license.jwt'] = 'missing'
        else:
            self.status.update(
                {log: 'missing', 'assets/kustomization.yaml': 'missing', 'assets/license.jwt': 'missing'}
            )
        if project or (directory and (directory / 'project.zip').is_file()):
            save(
                'supplementary/project.zip',
                lambda: project_zip(local_bytes(project or Path(deployment) / 'project.zip')),
            )
        else:
            self.status['supplementary/project.zip'] = 'missing'
        if setinit:

            def read_setinit():
                result = setinit_metadata(local_bytes(setinit).decode())
                if not result:
                    raise ValueError('Unrecognized SETINIT.')
                return (result + '\n').encode()

            save('supplementary/proc-setinit.txt', read_setinit)
        else:
            self.status['supplementary/proc-setinit.txt'] = 'missing'
        self.status['supplementary/ark'] = 'missing'
        if ark:
            try:
                root = safe_path(ark)
            except ValueError:
                self.status['supplementary/ark'] = 'inaccessible'
                return
            for path in sorted(root.glob('viya_deployment_report_*.html')):
                suffix = path.name[len('viya_deployment_report_') : -5]
                if not scalar(suffix):
                    continue
                data_path = root / f'viya_deployment_report_data_{suffix}.json'
                try:
                    html, data = ark_pair(local_bytes(path), local_bytes(data_path), self.ns)
                except (OSError, ValueError, KeyError, TypeError, AttributeError):
                    self.status['supplementary/' + path.name] = 'partial'
                    continue
                self.put('supplementary/' + path.name, html)
                self.put('supplementary/' + data_path.name, data)
                self.status['supplementary/ark'] = 'completed'

    def finish(self, output):
        # Even with RBAC denial retain importer layout and explicit source statuses.
        for prefix, placeholder in [
            ('versions/', 'versions/collection-status.json'),
            ('kubernetes/', 'kubernetes/collection-status.json'),
        ]:
            if not any((self.root / k).is_file() for k in self.status if k.startswith(prefix)):
                self.put(placeholder, encoded({'status': 'partial'}))
        epoch = int(
            os.environ.get('SOURCE_DATE_EPOCH', int(datetime.datetime.now(datetime.timezone.utc).timestamp()))
        )
        self.put(
            'manifest/sources.json',
            encoded(
                {
                    'version': '1.0.0-preview',
                    'collected_utc': datetime.datetime.fromtimestamp(
                        epoch, datetime.timezone.utc
                    ).isoformat(),
                    'sources': self.status,
                }
            ),
        )
        manifest = []
        for p in sorted(self.root.rglob('*')):
            if p.is_file():
                raw = p.read_bytes()
                manifest.append(
                    encoded(
                        {
                            'path': p.relative_to(self.root).as_posix(),
                            'bytes': len(raw),
                            'sha256': hashlib.sha256(raw).hexdigest(),
                        }
                    )
                )
        self.put('manifest/files.jsonl', b''.join(manifest))
        with tempfile.NamedTemporaryFile(dir=output.parent) as tmp:
            with gzip.GzipFile(filename='', fileobj=tmp, mode='wb', mtime=0) as zipped, tarfile.open(
                fileobj=zipped, mode='w'
            ) as archive:
                for p in sorted(self.root.rglob('*')):
                    if p.is_file():
                        raw = p.read_bytes()
                        info = tarfile.TarInfo(p.relative_to(self.root).as_posix())
                        info.size = len(raw)
                        info.mode = 0o600
                        archive.addfile(info, io.BytesIO(raw))
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name, output)


def main():
    cli, ns, context, deployment, project, ark, setinit, target = sys.argv[1:]
    os.umask(0o077)
    output = safe_path(target)
    if output.exists():
        raise ValueError('Output already exists.')
    with tempfile.TemporaryDirectory(prefix='sasone-viya-') as tmp:
        capture = Capture(Path(tmp) / 'bundle', cli, ns, context)
        capture.cluster()
        capture.optional(deployment, project, ark, setinit)
        capture.licence_order()
        capture.finish(output)
    print('Collection complete. Review manifest/sources.json for unavailable sources.')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        # CLI output and configuration content may be sensitive.
        sys.exit('Collection could not be completed (' + type(exc).__name__ + ').')
