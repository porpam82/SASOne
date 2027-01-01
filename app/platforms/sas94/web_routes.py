"""Static server resources and reverse-proxy routes, without connection strings."""
import re
from collections import defaultdict
from fnmatch import fnmatchcase
from urllib.parse import urlsplit, urlunsplit

from .capture_scope import capture_identity, same_capture
from .component_scope import retained_configuration
from .parsers import xml_tree, xml_ref


def configured_routes(path, raw):
    if re.search(r'/Web/WebAppServer/[^/]+/conf/startup\.prerequisites$', path):
        # SAS prerequisite server rows contain a timeout, not a second port.
        for line, text in enumerate(raw.decode('utf-8-sig', 'replace').splitlines(), 1):
            fields = re.fullmatch(
                r'\s*([\w.-]+)\s+([0-9]{1,5})\s+([0-9]{1,9})\s+'
                r'(SAS (?:Cache Locator|JMS Broker|Web Server)|The database server for [\w.-]+)\s*',
                text, re.ASCII)
            if fields and 0 < int(fields[2]) <= 65535:
                yield dict(kind='prerequisite', host=fields[1], port=str(int(fields[2])),
                           timeout=int(fields[3]), name=fields[4]), {'line':line}
        return
    if re.search(r'/Web/WebAppServer/[^/]+/conf/catalina\.properties$', path):
        for line, text in enumerate(raw.decode('utf-8', 'replace').splitlines(), 1):
            prop = re.fullmatch(r'\s*([\w.]+\.port)\s*=\s*(\d{1,5})\s*',text)
            if prop:
                yield dict(kind='port', name=prop[1], port=prop[2]), {'line':line}
    if re.search(r'/Web/WebServer/conf/[^/]+\.conf$', path, re.I):
        yield from apache_routes(raw)
        return
    if not re.search(r'/Web/WebAppServer/[^/]+/conf/server\.xml$', path):
        return
    try:
        root = xml_tree(raw)
    except (SyntaxError, ValueError):
        return
    for node in root.iter('Connector'):
        yield dict(kind='connector', port=node.get('port'), proxy=node.get('proxyName'),
                   external_port=node.get('proxyPort'), scheme=node.get('scheme')), xml_ref(node)
    for node in root.iter('Resource'):
        for key in ('url','xaProperties.url','brokerURL','xaProperties.brokerURL'):
            endpoint = re.match(r'(jdbc:postgresql|ssl|tcp)://([\w.-]+):(\d{1,5})(?:[/?]|$)', node.get(key,''))
            if (endpoint and 0 < int(endpoint[3]) < 65536
                    and (endpoint[1]=='jdbc:postgresql') == key.endswith('url')):
                name = node.get('name','').split('/')[-1] if endpoint[1]=='jdbc:postgresql' else 'JMS'
                yield dict(kind='resource', name=name, host=endpoint[2], port=endpoint[3]), xml_ref(node,key)


def apache_routes(raw):
    """Only unconditional, literal routes. Keep virtual hosts and balancers separate."""
    scopes = []
    directives = []
    names = defaultdict(set)
    for line, text in enumerate(raw.decode('utf-8-sig', 'replace').splitlines(), 1):
        text = text.strip()
        if text.startswith('</'):
            end = re.fullmatch(r'</([\w]+)>', text)
            if not end or not scopes or scopes[-1][0] != end[1].lower():
                return
            scopes.pop()
            continue
        if text.startswith('<'):
            block = re.fullmatch(r'<([\w]+)(?:\s+([^>]*))?>', text)
            if not block:
                return
            scopes.append((block[1].lower(), block[2] or '', line))
            continue
        tags = [s[0] for s in scopes]
        if tags not in ([], ['proxy'], ['virtualhost'], ['virtualhost','proxy']):
            continue
        vhost = scopes[0][2] if tags[:1] == ['virtualhost'] else 0
        if tags[-1:] == ['proxy']:
            group = re.fullmatch(r'balancer://([\w.-]+)', scopes[-1][1], re.I)
            member = re.fullmatch(r'BalancerMember\s+https?://([\w.-]+):(\d{1,5})/?(?:\s+[\w.=-]+)*',text,re.I)
            if group and member:
                directives.append((dict(kind='member',group=group[1],host=member[1],port=member[2]),line,vhost))
            continue
        name = re.fullmatch(r'ServerName\s+([\w.-]+)(?::\d+)?',text,re.I)
        if name and vhost:
            names[vhost].add(name[1].lower())
        include = re.fullmatch(r'Include(?:Optional)?\s+"?(conf/[\w.*-]+\.conf)"?', text,re.I)
        if include and not vhost:
            directives.append((dict(kind='include',path=include[1]),line,0))
        route = re.fullmatch(r'(?i:ProxyPass)\s+(/[\w.-]+)/?\s+(?i:balancer)://([\w.-]+)\1/?',text)
        direct = re.fullmatch(r'(?i:ProxyPass)\s+(/[\w.-]+)/?\s+(?i:https?)://([\w.-]+):(\d{1,5})\1/?',text)
        if route:
            directives.append((dict(kind='context',group=route[2],context=route[1]),line,vhost))
        if direct:
            group = 'direct@' + str(line)
            directives.extend([(dict(kind='member',group=group,host=direct[2],port=direct[3]),line,vhost),
                               (dict(kind='context',group=group,context=direct[1]),line,vhost)])
    if not scopes:
        for value,line,vhost in directives:
            if vhost:
                if len(names[vhost]) != 1:
                    continue
                value.update(virtual_host=next(iter(names[vhost])), virtual_block=vhost)
            yield value, {'line':line}


def routes(model):
    """Match an actual member to a unique configured connector, with paths and owners."""
    if hasattr(model, '_web_routes'):
        return model._web_routes
    catalog = {s['id']:s for s in model.r.bundle.get('sources', [])}
    index = defaultdict(list)
    for f in model.r.facts_by_key({'inventory.web_routes'}):
        value = f.get('value')
        if (f.get('status')!='confirmed' or f.get('evidence_class')!='file_configuration'
                or not isinstance(value,dict) or not f.get('scope',{}).get('host')
                or not f.get('source',{}).get('path') or not f['source'].get('source_id')
                or retained_configuration(f['source']['path'])):
            continue
        required = {'include':('path',), 'prerequisite':('name','host','port'), 'port':('name','port'), 'member':('host','group','port'),
                    'connector':('port',), 'context':('context','group'), 'resource':('name','host','port')}
        kind = value.get('kind')
        if isinstance(kind,str) and kind in required and all(isinstance(value.get(k),str) for k in required[kind]):
            index[kind].append(f)
    connectors = []
    for c in index['connector']:
        port = c['value']['port'] or ''
        if port.startswith('${'):
            props = [p for p in index['port'] if p['scope']['host']==c['scope']['host']
                     and p['source']['path']==c['source']['path'].removesuffix('server.xml')+'catalina.properties'
                     and same_capture(p,c,catalog) and '${'+p['value']['name']+'}'==port]
            if len(props)!=1:
                continue
            c = dict(c,value=dict(c['value'],port=props[0]['value']['port']),sources=[props[0]['source']])
        connectors.append(c)
    result = []
    for member in index['member']:
        value = member['value']
        path = member['source']['path']
        web_root, sep, relative = path.rpartition('/Web/WebServer/')
        if not sep:
            continue
        includes = []
        if relative not in {'conf/sas.conf','conf/httpd.conf'}:
            includes = [f for f in index['include'] if f['source']['path']==web_root+sep+'conf/httpd.conf'
                        and f['scope']['host']==member['scope']['host'] and same_capture(member,f,catalog)
                        and fnmatchcase(relative,f['value']['path'])]
            if not includes:
                continue
        matches = [c for c in connectors if c['value']['port']==value['port']
                   and same_capture(c,member,catalog)
                   and c['source']['path'].startswith(web_root+'/Web/WebAppServer/')
                   and model.scope.belongs(member['scope']['host'],c['scope']['host'])
                   and model.scope.belongs(value['host'],c['scope']['host'])]
        if len(matches)==1:
            contexts = [f for f in index['context'] if f['value']['group']==value['group']
                        and same_capture(f,member,catalog) and f['scope']['host']==member['scope']['host']
                        and (not value.get('virtual_block') or f['value'].get('virtual_block')==value['virtual_block'])
                        and f['source']['source_id']==member['source']['source_id']]
            result.append((matches[0],dict(member,sources=[f['source'] for f in includes]),contexts))
    model._web_routes = index, result
    return index, result


def proxy_urls(model, rows):
    from .remaining_data import rec
    catalog = {s['id']:s for s in model.r.bundle.get('sources', [])}

    def sourced_together(record, connector):
        refs = record.get('sources', [])
        capture = capture_identity(connector, catalog)
        return (capture[0] != 'source' and bool(refs)
                and all(same_capture({'source':ref},connector,catalog) for ref in refs))

    _, pairs = routes(model)
    if not pairs:
        return
    # A configured listener may serve unrelated applications. Require a
    # registered context at the member port, or independent paired origins.
    origins = defaultdict(list)
    for row in rows:
        endpoint = row['url']
        for target in endpoint.get('external_connections',[]):
            source = urlsplit(endpoint['value'])
            destination = urlsplit(target)
            origins[(source.scheme,source.netloc.lower(),destination.scheme,
                     destination.hostname,destination.port or (443 if destination.scheme=='https' else 80))].append(endpoint)
    for row in rows:
        record = row['url']
        if not record.get('value') or any(record.get(k) for k in (
                'external_connections','management_console','ambiguous_owner')):
            continue
        url = urlsplit(record['value'])
        if url.query or url.fragment or not url.hostname or record.get('status') in {'conflict','provided','inferred'}:
            continue
        choices = defaultdict(list)
        for connector, member, contexts in pairs:
            route = connector['value']
            if not sourced_together(record,connector) or not model.scope.belongs(url.hostname,member['scope']['host']):
                continue
            for context in contexts:
                if context['value']['context']!=url.path.rstrip('/'):
                    continue
                scheme, domain, port = (route.get(k) for k in ('scheme','proxy','external_port'))
                if (scheme not in {'http','https'} or not isinstance(domain,str) or not isinstance(port,str)
                        or not re.fullmatch(r'[\w.-]+',domain or '')
                        or not re.fullmatch('[0-9]{1,5}',port or '') or not 0<int(port)<65536):
                    continue
                paired = origins.get((url.scheme,url.netloc.lower(),scheme,domain.lower(),int(port)))
                paired = [r for r in paired or [] if sourced_together(r,connector)]
                registry = record.get('registered_context')
                direct = (registry and row.get('product',{}).get('value') and
                          sourced_together(row['product'],connector) and
                          url.port is not None and str(url.port)==route['port'] and registry==url.path.rstrip('/'))
                vhost = context['value'].get('virtual_host')
                if (vhost and vhost != domain.lower()) or not (direct or paired):
                    continue
                authority = domain if (scheme, port) in {('https','443'),('http','80')} else domain+':'+port
                choices[urlunsplit((scheme,authority,url.path,'',''))].extend([connector,member,context,*paired])
        if len(choices)==1 and record['value'] not in choices:
            value, refs = next(iter(choices.items()))
            external = rec(value,[record,*refs],'Exact ProxyPass context, backend member and connector proxy settings.')
            if external.get('value'):
                row['url']=dict(external,internal_endpoint=record)
