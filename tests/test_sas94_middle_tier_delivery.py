"""Collected paths and the final Word cells for three SAS 9.4 configuration families."""
from hashlib import sha256
import shlex
import shutil

import pytest

from app.documents.text_ranges import text_of
from app.platforms.sas94.log_locations import LogData, render as render_logs
from app.platforms.sas94.remaining_data import RemainingData
from app.platforms.sas94.remaining_sections import render
from app.platforms.sas94.web_routes import configured_routes
from tests.test_sas94_allinone_discovery import put
from tests.test_sas94_native_discovery import inventory
from tests.test_sas94_product_urls import model, properties
from tests.test_sas94_shell_entry import package, run, tools_path
from tests.test_sas94_web_product_logs import application


@pytest.mark.parametrize('select_parent', [True, False])
def test_local_configuration_catalogue(tmp_path, select_parent):
    home = tmp_path / 'home'
    level = home / 'config' / 'lEv17'
    paths = {
        'wEb/WebAppServer/Payments/conf/SERVER.XML': 'web_server_xml',
        'Web/geode/instances/cache-east/GEMFIRE.properties': 'geode_instance_properties',
        'Web/gemfire/config/gemfire.properties': 'gemfire_config_properties',
        'Web/WebServer/conf/frontend.conf': 'httpd_conf_fragment',
        'Admin/MetadataServer/sasv9_nocluster.cfg': 'metadata_context_options',
    }
    for path in paths:
        put(level, path, '# synthetic\n')
    blocked = ['Web/WebServer/conf/original/frontend.conf','Web/WebServer/conf/SmHost.conf',
               'Web/WebAppServer/Payments/conf/web.xml.orig','rstropts/users/operator/sasv9.cfg']
    for path in blocked:
        put(level,path,'unused\n')
    linked = level / 'Web/WebServer/conf/linked.conf'
    linked.symlink_to(level / 'Web/WebServer/conf/frontend.conf')
    foreign = 'Other/Web/WebServer/conf/outside.conf'
    put(level,foreign,'# foreign\n')
    for native in [True,False]:
        work = tmp_path / str(native)
        work.mkdir()
        executables = tools_path(work)
        if not native:
            finder = executables / 'find'
            finder.unlink()
            finder.write_text('#!/bin/sh\ncase $1 in */discovery-find-probe) exit 2;; esac\nexec ' +
                              shlex.quote(shutil.which('find')) + ' "$@"\n')
            finder.chmod(0o700)
        proc, out = run(work,'--offline','--sas-home',home,'--config-root', level.parent if select_parent else level,
                        '--file-content','extracts','--scan-seconds','30',tools=executables)
        assert proc.returncode == 0
        actual = inventory(package(out)[0])
        assert {k:actual[str(level/k)][0] for k in paths} == paths
        assert not {str(k):actual[str(level/k)] for k in blocked if str(level/k) in actual}
        assert actual[str(linked)][1] == 'not_available'
        assert str(level/foreign) not in actual


@pytest.mark.parametrize('enabled,owner,visible', [('true','node-a',True),('false','node-a',False),('true','node-b',False)])
def test_custom_web_definition_word_table(tmp_path,enabled,owner,visible):
    data = application(tmp_path, logical='PaymentsWeb',definition='blue_pool',enabled=enabled,owner=owner)
    nodes, _ = render('webapps',RemainingData(data.r),'node-a')
    content = ' '.join(text_of(n) for n in nodes)
    assert ('PaymentsWeb' in content) == visible
    assert ('SAS Studio Mid-Tier' in content) == visible


@pytest.mark.parametrize('change', ['valid','host','capture','context','port','missing_include','vhost','conditional'])
def test_public_interface_requires_matching_registry_and_route(tmp_path,change):
    subject = model(tmp_path,properties())
    package_ref = {'path':'capture.tgz','sha256':'a'*64}
    for src in subject.r.bundle['sources']:
        if src['path'].endswith('DocB.xml'):
            src['package'] = package_ref
    base = '/deploy/Lev3/Web/'
    block = ('<VirtualHost *:443>\nServerName ' + ('unrelated.example' if change=='vhost' else 'public.example') +
             '\nProxyPass /CustomRoot http://node-a:8443/CustomRoot\n</VirtualHost>')
    if change=='conditional':
        block='<IfDefine DISABLED>\n'+block+'\n</IfDefine>'
    files = {'WebAppServer/Payments/conf/server.xml': '<Server><Connector port="8443" scheme="https" proxyName="public.example" proxyPort="443"/></Server>',
             'WebServer/conf/httpd.conf': '# none' if change=='missing_include' else 'Include conf/front*.conf',
             'WebServer/conf/frontend.conf': block.replace('CustomRoot','Other') if change=='context' else block}
    if change=='port':
        files['WebAppServer/Payments/conf/server.xml']=files['WebAppServer/Payments/conf/server.xml'].replace('8443','8180')
    for path, config in files.items():
        path=base+path
        raw=config.encode()
        digest=sha256(raw).hexdigest()
        apache=path.endswith('frontend.conf')
        subject.r.bundle['sources'].append({'id':path,'path':path,'sha256':digest,
            'package': {'path':'other','sha256':'b'*64} if apache and change=='capture' else package_ref})
        for value,ref in configured_routes(path,raw):
            subject.r.facts.append(dict(key='inventory.web_routes',value=value,status='confirmed',
                evidence_class='file_configuration',scope={'host':'foreign' if apache and change=='host' else 'node-a'},
                source=dict(source_id=path,path=path,sha256=digest,**ref)))
    nodes, _ = render('urls', subject)
    text = ' '.join(text_of(n) for n in nodes)
    assert ('https://public.example/CustomRoot' in text) == (change=='valid')
    assert ('https://node-a:8443/CustomRoot' in text) == (change!='valid')


def test_unc_and_foreign_paths_stay_out_of_local_log_cells(tmp_path):
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_log_locations import source
    from tests.test_sas94_key_configuration import sample
    from app.platforms.sas94.evidence import consolidate
    facts=source(tmp_path,'services.rmi.log.file.name=//other/share/runtime.log\n'
                          'services.rmi.console.log.file.name=/var/log/console.log', explicit=True)
    data=LogData(Resolver(consolidate([sample(),facts]),{}))
    rows, omitted=data.report_projection('node-a')
    assert any(r['path']['value']=='/var/log/console.log' for r in rows)
    assert any(r['row']['path'].get('value')=='//other/share/runtime.log' for r in omitted)
    nodes, _, _=render_logs(data,'node-a')
    text=' '.join(text_of(n) for n in nodes)
    assert '/var/log/console.log' in text and '//other/share' not in text


def test_explicit_foreign_log_owner_preserves_review_evidence(tmp_path):
    from app.platforms.sas94.evidence import consolidate
    from app.platforms.sas94.report import Resolver
    from tests.test_sas94_key_configuration import sample
    from tests.test_sas94_log_locations import source
    data = LogData(Resolver(consolidate([sample(),source(tmp_path,
        'services.rmi.log.file.name=/archive/app.log\nservices.rmi.console.log.file.name=/var/log/console.log',
        explicit=True)]),{}))
    for evidence in data.records:
        if evidence.get('path')=='/archive/app.log':
            evidence['target_host']='other-machine'
    visible, omitted=data.report_projection('node-a')
    assert '/var/log/console.log' in [r['path']['value'] for r in visible]
    assert '/archive/app.log' not in [r['path']['value'] for r in visible]
    excluded=next(r for r in omitted if r['reason']=='destination_owned_by_another_host')
    assert excluded['row']['path']['sources'][0]['sha256']
