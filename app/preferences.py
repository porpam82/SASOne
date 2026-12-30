"""Atomic per-user preferences kept outside the fixed SQLite schema."""
from __future__ import annotations
import json, os, re, tempfile
from pathlib import Path
from .config import DATA_DIR
_SAFE = re.compile(r'^[A-Za-z0-9_-]{1,128}$')
_COUNTRIES = {'PT','US','GB','DE','FR','ES','NL','BR','CA','AU','IE','IT','BE','CH','AT','SE','NO','DK','FI','PL','IN','JP','SG','ZA'}
def _path(user_id):
    if not isinstance(user_id,str) or not _SAFE.fullmatch(user_id): raise ValueError('Invalid user id')
    root=DATA_DIR/'preferences'; root.mkdir(parents=True,exist_ok=True,mode=0o700); root.chmod(0o700)
    return root/f'{user_id}.json'
def load(user_id):
    p=_path(user_id)
    if not p.exists(): return {}
    with p.open(encoding='utf-8') as f: value=json.load(f)
    return value if isinstance(value,dict) else {}
def save(user_id, values):
    p=_path(user_id); clean=dict(values)
    country=clean.get('home_country')
    if country is not None and (not isinstance(country,str) or not re.fullmatch(r'[A-Z]{2}',country) or country not in _COUNTRIES): clean.pop('home_country',None)
    fd,tmp=tempfile.mkstemp(prefix='.pref-',dir=str(p.parent),text=True)
    try:
        os.fchmod(fd,0o600)
        with os.fdopen(fd,'w',encoding='utf-8') as f: json.dump(clean,f,ensure_ascii=False,sort_keys=True); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,p); os.chmod(p,0o600)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    return clean

def country(value):
    value=(value or '').strip().upper()
    return value if re.fullmatch(r'[A-Z]{2}',value) and value not in {'XX','T1'} else 'UNKNOWN'
