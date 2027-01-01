"""Bounded, conservative projections for document text; originals stay untouched.

This is a policy for recognized secrets, not a claim that arbitrary prose can
be certified confidential-free. Structured secret fragments which cannot be
parsed safely are omitted rather than copied into an export.
"""
import json
import re
from collections.abc import Mapping

import yaml
from lxml import etree

REDACTED = '[REDACTED]'
OMITTED = '[Sensitive or ambiguous structured content omitted]'
MAX_TEXT = 2 * 1024 * 1024
MAX_NODES = 50000
MAX_DEPTH = 40
# Match a complete assignment name, including qualified SAS and Java options.
_KEY_SUFFIX = (r'password|passwd|pwd|(?<!by)(?<!com)pass|pword|pw|client[_-]?secret|'
               r'secretaccesskey|access[_-]?token|refresh[_-]?token|api[_-]?key|private[_-]?key|'
               r'(?:installation|activation|encrypt|gemfire_licen[cs]e)[_-]?key|pw\.sas\.keystore\.key|'
               r'oauth_bearer|token|authorization|credentials?|secret')
_KEY = r'(?:[\w.-]*(?:' + _KEY_SUFFIX + r'))'
_SECRET_KEYS = re.compile(r'(?:' + _KEY_SUFFIX + r')$', re.I)
_STRUCTURED_SECRET = re.compile(r'''(?ix)(?:["']?kind["']?\s*:\s*["']?Secret\b|secretGenerator\s*:|["']?(?:stringData|binaryData)["']?\s*:|["']?path["']?\s*:\s*["']?/(?:data|stringData|binaryData)(?:/|["'\s,}]))''')


def is_secret_key(value):
    return bool(_SECRET_KEYS.search(str(value)) or _SECRET_KEYS.search(re.sub(r'[^a-z0-9]', '', str(value).lower())))


def _text(text):
    text = re.sub(r'-----BEGIN [^-\n]*PRIVATE KEY-----.*?(?:-----END [^-\n]*PRIVATE KEY-----|\Z)', '[PRIVATE KEY REMOVED]', str(text), flags=re.S)
    text = re.sub(r'(?i)\{sas00[0-9]\}[A-Za-z0-9+/=_-]*', REDACTED, text)
    text = re.sub(r'(?i)(RequestHeader\s+(?:set|add|append)\s+Authorization\s+)("[^"\n]*"|\'[^\'\n]*\'|[^\n]+)', lambda m: m[1] + REDACTED, text)
    text = re.sub(r'(?i)(\bAuthorization\s*:\s*)(?:Bearer|Basic)\s+\S+', lambda m: m[1] + REDACTED, text)
    # Quoted assignments include spaces; unquoted values stop at delimiters.
    assignment = re.compile(r'(?i)(["\']?\b' + _KEY + r'["\']?\s*[:=]\s*)("[^"\n]*"|\'[^\'\n]*\'|[^\s,;<>\]]+)')
    text = assignment.sub(lambda m: m[1] + (REDACTED if m[2] != '[REDACTED' else m[2]), text)
    # SAS option syntax and shell environment assignments.
    text = re.sub(r'(?i)((?<![\w.-])-+(?:' + _KEY + r'|sp)\s+)("[^"\n]*"|\'[^\'\n]*\'|\S+)', lambda m: m[1] + REDACTED, text)
    text = re.sub(r'(?i)(-set\s+\S*(?:PASSWORD|PASSWD|TOKEN|SECRET|API_KEY)\s+)("[^"\n]*"|\'[^\'\n]*\'|\S+)', lambda m: m[1] + REDACTED, text)
    text = re.sub(r'(?is)(<(' + _KEY + r')(?:\s[^>]*)?>).*?(</\2\s*>)', lambda m: m[1] + REDACTED + m[3], text)
    text = re.sub(r'(?i)([a-z][a-z0-9+.-]*://)[^\s/@:]+:[^\s/@]+@', r'\1[REDACTED]@', text)
    text = re.sub(r'(?i)([?&](?:' + _KEY + r')=)[^&#\s]+', lambda m: m[1] + REDACTED, text)
    return text


class _BoundedLoader(yaml.SafeLoader):
    def __init__(self, stream):
        super().__init__(stream)
        self.nodes = self.depth = 0

    def compose_node(self, parent, index):
        self.nodes += 1
        self.depth += 1
        try:
            if self.nodes > MAX_NODES or self.depth > MAX_DEPTH or self.check_event(yaml.AliasEvent):
                raise ValueError('Structured content exceeds projection limits.')
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1

    def construct_mapping(self, node, deep=False):
        keys = [self.construct_object(key, deep=deep) for key, _ in node.value]
        try:
            if len(keys) != len(set(keys)):
                raise ValueError('Duplicate keys in structured source.')
        except TypeError as exc:
            raise ValueError('Non-scalar key in structured source.') from exc
        return super().construct_mapping(node, deep=deep)


def sanitize_value(value, *, secret_context=False, _depth=0, _budget=None):
    """Return an independent JSON-compatible projection preserving useful fields."""
    budget = [MAX_NODES] if _budget is None else _budget
    budget[0] -= 1
    if _depth > MAX_DEPTH or budget[0] < 0:
        return OMITTED
    def visit(item, context=False):
        return sanitize_value(item, secret_context=context, _depth=_depth + 1, _budget=budget)
    if isinstance(value, Mapping):
        is_secret = secret_context or str(value.get('kind', '')).casefold() == 'secret'
        target_secret = isinstance(value.get('target'), Mapping) and str(value['target'].get('kind', '')).casefold() == 'secret'
        patch_path = str(value.get('path', ''))
        patch_secret = bool(re.match(r'^/(?:data|stringData|binaryData)(?:/|$)', patch_path))
        result = {}
        for key, item in value.items():
            name = str(key)
            if (is_secret_key(name) or name in {'stringData', 'binaryData'}
                    or (is_secret and name == 'data')):
                result[name] = REDACTED
            elif name == 'secretGenerator':
                if isinstance(item, str) and item.startswith('[REDACTED'):
                    result[name] = item
                elif not isinstance(item, list):
                    result[name] = REDACTED
                else:
                    result[name] = [{k: (REDACTED if k == 'literals' else visit(v)) for k, v in entry.items()}
                                    if isinstance(entry, Mapping) else REDACTED for entry in item]
            elif name == 'value' and (patch_secret or (is_secret and 'op' in value)):
                result[name] = REDACTED
            elif name == 'patch' and target_secret:
                result[name] = visit(item, True) if not isinstance(item, str) else sanitize_source_text(item, secret_context=True)
            elif name == 'value' and is_secret_key(value.get('name', '')):
                result[name] = REDACTED
            else:
                result[name] = visit(item, is_secret)
        return result
    if isinstance(value, (list, tuple)):
        return [visit(item, secret_context) for item in value]
    if isinstance(value, str):
        if _STRUCTURED_SECRET.search(value):
            return sanitize_source_text(value, secret_context=secret_context)
        return _text(value)
    if value is None or isinstance(value, (int, float, bool)):
        return value
    return _text(str(value))


def sanitize_source_text(text, *, format_hint=None, secret_context=False):
    """Project YAML/JSON safely; malformed suspected secrets are omitted whole."""
    text = str(text)
    if not format_hint and not secret_context and re.fullmatch(r'\s*secretGenerator\s*:\s*', text):
        return text  # A heading contains no value; rendered examples use separate lines.
    if len(text) > MAX_TEXT:
        return OMITTED
    if text.lstrip().startswith('<') and re.search(r'\b' + _KEY + r'\b', text, re.I):
        try:
            if '<!DOCTYPE' in text.upper() or '<!ENTITY' in text.upper():
                return OMITTED
            root = etree.fromstring(text.encode(), etree.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
            changed = False
            for node in root.iter():
                if not isinstance(node.tag, str):
                    continue
                attrs = {etree.QName(k).localname.lower(): v for k, v in node.attrib.items()}
                key = attrs.get('name', etree.QName(node).localname)
                secret = is_secret_key(key)
                for key, value in list(node.attrib.items()):
                    name = etree.QName(key).localname.lower()
                    safe = REDACTED if is_secret_key(name) or (secret and name in {'value', 'defaultvalue', 'content'}) else _text(value)
                    if safe != value:
                        node.set(key, safe)
                        changed = True
                for child in (node.iter() if secret else [node]):
                    if child.text:
                        safe = REDACTED if secret and child.text.strip() else _text(child.text)
                        if safe != child.text:
                            child.text = safe
                            changed = True
            return etree.tostring(root, encoding='unicode') if changed else text
        except (etree.XMLSyntaxError, ValueError, RecursionError):
            return OMITTED
    structured = secret_context or format_hint in {'yaml', 'yml', 'json'} or bool(_STRUCTURED_SECRET.search(text))
    if not structured:
        return _text(text)
    try:
        documents = list(yaml.load_all(text, Loader=_BoundedLoader))
        if not documents or any(not isinstance(d, (dict, list)) for d in documents):
            return OMITTED if secret_context or _STRUCTURED_SECRET.search(text) else _text(text)
        safe = [sanitize_value(d, secret_context=secret_context) for d in documents]
        if safe == documents:
            return _text(text)
        if format_hint == 'json':
            return json.dumps(safe[0] if len(safe) == 1 else safe, ensure_ascii=False)
        return yaml.safe_dump_all(safe, sort_keys=False, allow_unicode=True).rstrip('\n')
    except (yaml.YAMLError, ValueError, TypeError, RecursionError):
        return OMITTED


def redact(text):
    return sanitize_source_text(text)
