"""Static authentication markers from deployed sources. No identity values leave this parser."""
from collections import defaultdict
from pathlib import PurePosixPath
import re

from lxml import etree

from .parsers import xml_tree

INSTANCE = re.compile(r'(.+/Web/WebAppServer/[^/]+)/(.+)', re.I)
LOGON = r'sas_webapps/(?:sas\.svcs\.logon\.war|SASLogon(?:\.war)?)/'
RULES = (
    ('SAS Authentication', {'constraint commented', 'metadata login module'}),
    ('Container authentication', {'login constraint', 'container login', 'container realm'}),
    ('Web server authentication', {'constraint commented', 'remote user valve'}),
    ('SPNEGO', {'login constraint', 'spnego login', 'kerberos realm'}),
    ('Fallback authentication', {'constraint commented', 'fallback page', 'fallback valve'}),
    ('Trusted authentication', {'trusted enabled'}),
    ('Custom authentication', {'custom authentication filter'}),
    ('OAuth 2.0', {'oauth enabled'}),
    ('MFA (TOTP)', {'MFA selection enabled', 'TOTP provider'}),
    ('MFA (email/SMS)', {'MFA selection enabled', 'simple provider'}),
)


def markers(path, raw):
    name = PurePosixPath(path).name
    instance = INSTANCE.fullmatch(path)
    if not instance:
        if name != 'sasauth.conf' and not re.fullmatch(r'sasv9(?:_usermods)?\.cfg', name, re.I):
            return
        for line, text in enumerate(raw.decode('utf-8-sig', 'replace').splitlines(), 1):
            if name == 'sasauth.conf' and re.fullmatch(r'\s*methods\s*=\s*pam\s*', text, re.I):
                yield 'sas.core_authentication', 'PAM', line
            if name != 'sasauth.conf':
                if re.match(r'^\s*-(?:authpd|authproviderdomain)\s+\(\s*(?:LDAP|ADIR):', text, re.I):
                    yield 'sas.core_authentication', 'Directory authentication', line
                if re.fullmatch(r'\s*-sspi\s*', text, re.I):
                    yield 'sas.core_authentication', 'Integrated Windows Authentication', line
        return
    relative = instance[2]
    is_logon = re.match(LOGON, relative, re.I)
    key = 'inventory.web_authentication_signals'
    if is_logon and relative.endswith('/WEB-INF/classes/application.properties'):
        recognized = {
            ('cas.authn.mfa.core.provider-selection.provider-selection-enabled', 'true'): 'MFA selection enabled',
            ('cas.authn.mfa.triggers.global.global-provider-id', 'mfa-gauth'): 'TOTP provider',
            ('cas.authn.mfa.triggers.global.global-provider-id', 'mfa-simple'): 'simple provider',
            ('sas.web.authentication.trusted', 'true'): 'trusted enabled',
            ('cas.authn.oauth.enabled', 'true'): 'oauth enabled',
        }
        for line, text in enumerate(raw.decode('utf-8-sig', 'replace').splitlines(), 1):
            prop, sep, value = text.strip().partition('=')
            if sep:
                marker = recognized.get((prop.strip(), value.strip()))
                if value.strip().casefold() == 'bypassmfagroup' and prop.strip().casefold() == 'sas.authn.mfa.bypass.groupname':
                    marker = 'MFA bypass group referenced'
                if marker:
                    yield key, marker, line
        return
    if relative == 'conf/jaas.config':
        for match in re.finditer(rb'(?m)^\s*PFS\s*\{\s*(?:com\.sas\.[\w.]+\.)?OMILoginModule\s+required\b', raw):
            yield key, 'metadata login module', raw.count(b'\n', 0, match.start()) + 1
        return
    web_xml = is_logon and relative.endswith('/WEB-INF/web.xml')
    if not (web_xml or relative in {'conf/server.xml', 'conf/Catalina/localhost/SASLogon.xml'}
            or is_logon and relative.endswith('/META-INF/context.xml')):
        return
    try:
        root = xml_tree(raw)
    except (ValueError, SyntaxError):
        return
    if web_xml:
        constraint = root.findall('{*}security-constraint')
        for node in constraint:
            if any(n.text in {'/*', '/login', '/login/*'} for n in node.iter('{*}url-pattern')):
                yield key, 'login constraint', node.sourceline
        if not constraint:
            for node in root.xpath('//comment()'):
                if re.search(r'<security-constraint(?:\s[^>]*)?>.*?</security-constraint>', node.text or '', re.S):
                    yield key, 'constraint commented', node.sourceline
        for node in root.findall('{*}login-config/{*}auth-method'):
            label = {'BASIC':'container login', 'FORM':'container login', 'SPNEGO':'spnego login'}.get(node.text)
            if label:
                yield key, label, node.sourceline
        for mapping in root.findall('{*}filter-mapping'):
            if mapping.findtext('{*}url-pattern') not in {'/login','/*'}:
                continue
            for definition in root.findall('{*}filter'):
                cls = definition.findtext('{*}filter-class', '')
                if (definition.findtext('{*}filter-name') == mapping.findtext('{*}filter-name')
                        and cls.endswith('AuthenticationFilter') and not cls.startswith(('org.springframework.', 'com.sas.', 'org.jasig.', 'org.apereo.'))):
                    yield key, 'custom authentication filter', definition.sourceline
        for node in root.findall('{*}error-page'):
            if (node.findtext('{*}error-code') == '401' and
                    node.findtext('{*}location') in {'/templates/error/401.html','/401Fallback.jsp'}):
                yield key, 'fallback page', node.sourceline
        return
    for node in root.iter():
        if not isinstance(node.tag, str):
            continue
        tag = etree.QName(node).localname
        cls = node.get('className', '').rsplit('.', 1)[-1]
        marker = {('Realm','JNDIRealm'):'container realm', ('Realm','GSSContextEstablishedRealm'):'kerberos realm',
                  ('Valve','SasFallbackAuthenticatorValve'):'fallback valve'}.get((tag,cls))
        if (tag, cls) == ('Valve', 'PrincipalFromRequestHeadersValve') and node.get('userHeader','').lower() in {'remote_user','x-remote-user','iv-user','sm_user'}:
            marker = 'remote user valve'
        if marker:
            yield key, marker, node.sourceline


def classified(resolver, host):
    """Join markers within one captured WAS instance, retaining every contributing fact."""
    from .capture_scope import capture_identity
    catalog = {s['id']:s for s in resolver.bundle.get('sources', [])}
    scopes = defaultdict(lambda: defaultdict(list))
    for f in resolver.facts_by_key({'inventory.web_authentication_signals'}):
        if f.get('status') != 'confirmed' or not resolver.same_host(f.get('scope', {}).get('host'), host):
            continue
        source = f['source']
        instance = INSTANCE.fullmatch(source.get('path', ''))
        capture = capture_identity(f, catalog)
        if instance and capture and isinstance(f['value'], str):
            scopes[capture, instance[1]][f['value']].append(f)
    found = defaultdict(list)
    for signals in scopes.values():
        for label, required in RULES:
            if required <= signals.keys():
                found[label].extend(f for marker in sorted(required) for f in signals[marker])
    return found
