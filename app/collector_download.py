"""Deterministic distribution of the Linux SAS 9.4 collector."""
from functools import lru_cache
import gzip
import hashlib
from io import BytesIO
import re
import tarfile
from .config import ROOT


@lru_cache(maxsize=1)
def package():
    root = ROOT / 'collectors' / 'sas94'
    source = (root / 'collect_sas94.sh').read_text(encoding='utf-8')
    match = re.search(r'(?:COLLECTOR_)?VERSION=[\'\"]?([0-9]+\.[0-9]+\.[0-9]+)', source)
    if not match:
        raise ValueError('A versão do Collector não está identificada.')
    name = 'SAS94_Collector_v' + match.group(1)
    # The repository retains the historical Python and PowerShell collectors
    # for compatibility and source review. The portal package is deliberately
    # limited to the supported Linux shell distribution.
    linux_names = {
        path.name for path in root.iterdir()
        if path.is_file() and not path.is_symlink() and not path.name.startswith('.')
        and (path.suffix in {'.sh', '.awk', '.sas', '.tsv', '.md'} or path.name == 'file_catalog.tsv')
    }
    return _archive(name, root, linux_names)


VIYA_VERSION = '1.0.0-preview'


@lru_cache(maxsize=1)
def viya_package():
    return _archive('SASViya4_Collector_v' + VIYA_VERSION, ROOT / 'collectors' / 'viya4',
                    {'collect_viya4.sh', 'capture.py', 'README.md', 'QUICKSTART.md'})


def _archive(name, root, members):
    output = BytesIO()
    with gzip.GzipFile(filename='', fileobj=output, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w') as archive:
            for member in sorted(members):
                path = root / member
                if path.is_symlink():
                    raise ValueError('Invalid distribution member.')
                raw = path.read_bytes()
                info = tarfile.TarInfo(name + '/' + path.name)
                info.size, info.mtime = len(raw), 0
                info.mode = 0o755 if path.suffix in {'.sh','.py'} else 0o644
                archive.addfile(info, BytesIO(raw))
    content = output.getvalue()
    return name + '.tar.gz', content, hashlib.sha256(content).hexdigest()
