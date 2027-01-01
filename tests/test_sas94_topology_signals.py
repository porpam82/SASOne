"""Static configuration and capture boundaries, independent of the private research corpus."""
from copy import deepcopy
from io import BytesIO

from PIL import Image
import pytest

from app.platforms.sas94.authentication import markers, classified
from app.platforms.sas94.architecture import ArchitectureData, diagram_png
from app.platforms.sas94.product_urls import environment_endpoints
from app.platforms.sas94.report import Resolver
from app.platforms.sas94.topology import axes, installation_scopes, shared_files, topology_markers, KEY

BASE = '/test/Lev2/Web/WebAppServer/Test_1/'
APP = 'sas_webapps/sas.svcs.logon.war/WEB-INF/'
COMMENT = '<!-- <security-constraint></security-constraint> -->'
ACTIVE = '<security-constraint><web-resource-collection><url-pattern>/login</url-pattern></web-resource-collection></security-constraint>'


def observed(bundle, path, key, value, package='a', host='node'):
    ident = str(len(bundle['sources']))
    bundle['sources'].append(dict(id=ident,path=path,sha256='a'*64,hash_basis='source_content',
                                  collection_host=host,package={'path':package,'sha256':'b'*64}))
    bundle['facts'].append(dict(key=key,value=value,id='f'+ident, scope={'host':host},status='confirmed',
                                source={'source_id':ident,'path':path,'sha256':'a'*64}))


@pytest.mark.parametrize('mode,files', [
    ('SAS Authentication', [(APP+'web.xml', COMMENT),('conf/jaas.config','PFS { com.sas.test.OMILoginModule required; };')]),
    ('Container authentication', [(APP+'web.xml', ACTIVE+'<login-config><auth-method>BASIC</auth-method></login-config>'),
                                  ('conf/server.xml','<Realm className="org.apache.catalina.realm.JNDIRealm"/>')]),
    ('Web server authentication', [(APP+'web.xml',COMMENT),('conf/server.xml','<Valve className="PrincipalFromRequestHeadersValve" userHeader="X-Remote-User"/>')]),
    ('SPNEGO', [(APP+'web.xml', ACTIVE+'<login-config><auth-method>SPNEGO</auth-method></login-config>'),
                ('conf/server.xml','<Realm className="GSSContextEstablishedRealm"/>')]),
    ('Fallback authentication', [(APP+'web.xml',COMMENT+'<error-page><error-code>401</error-code><location>/401Fallback.jsp</location></error-page>'),
                                 ('conf/server.xml','<Valve className="SasFallbackAuthenticatorValve"/>')]),
    ('Trusted authentication', [(APP+'classes/application.properties','sas.web.authentication.trusted=true')]),
    ('Custom authentication', [(APP+'web.xml','<filter><filter-name>x</filter-name><filter-class>org.example.CustomAuthenticationFilter</filter-class></filter><filter-mapping><filter-name>x</filter-name><url-pattern>/login</url-pattern></filter-mapping>')]),
    ('OAuth 2.0', [(APP+'classes/application.properties','cas.authn.oauth.enabled=true')]),
    ('MFA (TOTP)', [(APP+'classes/application.properties','cas.authn.mfa.core.provider-selection.provider-selection-enabled=true\ncas.authn.mfa.triggers.global.global-provider-id=mfa-gauth')]),
    ('MFA (email/SMS)', [(APP+'classes/application.properties','cas.authn.mfa.core.provider-selection.provider-selection-enabled=true\ncas.authn.mfa.triggers.global.global-provider-id=mfa-simple')]),
])
def test_configured_authentication(mode,files):
    b = dict(sources=[],facts=[])
    for fname,text in files:
        if fname.endswith('.xml'):
            text = '<root>'+text+'</root>'
        for key,value,_ in markers(BASE+fname,text.encode()):
            observed(b,BASE+fname,key,value)
    assert set(classified(Resolver(b,{}),'node')) == {mode}
    assert not classified(Resolver(b,{}),'another')
    if len(files)>1:
        b['sources'][-1]['package']['path']='other'
        assert not classified(Resolver(b,{}),'node')


def test_core_auth_and_mfa_group_do_not_supply_a_web_provider():
    assert list(markers('/sys/sasauth.conf',b'methods=pam'))[0][1]=='PAM'
    assert list(markers('/sas/sasv9.cfg',b'-AUTHPD (LDAP:domain)\n-SSPI'))[-1][1]=='Integrated Windows Authentication'
    assert not list(markers('/sas/sasv9.cfg',b'-AUTHPD PAM'))
    result = list(markers(BASE+APP+'classes/application.properties',b'sas.authn.mfa.bypass.groupname=bYpAssMfAgRoup'))
    assert [v for _,v,_ in result]==['MFA bypass group referenced']


def test_named_endpoint_rejects_secret_urls_and_unrelated_paths():
    xml=b'<sas-environment><application name="Test" url="https://example.test/x"/><application name="Bad" url="https://example.test/x?k=v"/></sas-environment>'
    assert list(environment_endpoints('/lev/Web/Common/sas-environment.xml',xml))==[({'product':'Test','url':'https://example.test/x'},1)]
    assert not list(environment_endpoints('/tmp/sas-environment.xml',xml))


def test_scheduler_capacity_and_busy_nodes(tmp_path):
    from tests.test_sas94_multihost_word import installation
    bundle,_=installation(tmp_path,4,grid=False)
    sample=next(f for f in bundle['facts'] if f['key']=='system.hostname')
    bundle['facts'].append(dict(sample,key='inventory.grid_observations',value={'probe':'bhosts','records':[
        dict(HOST_NAME='synthetic-'+str(i),STATUS=status,MAX=max_jobs)
        for i,(status,max_jobs) in enumerate([('ok','0'),('closed_Full','8'),('closed_Busy','2'),('unavail','10')],1)]}))
    hosts=ArchitectureData(Resolver(bundle,{})).hosts()
    assert {h['hostname']['value'].split('.')[0] for h in hosts if any('LSF execution' in r['value'] for r in h['roles'])}=={'synthetic-2','synthetic-3'}


def test_axes_and_capture_isolation():
    b=dict(sources=[],facts=[])
    for filename,raw in [('lsb.hosts','Begin Host\nHOST_NAME MXJ\na 0\nEnd Host'),
                         ('lsf.cluster.example','Begin Host\nHOSTNAME server\na 1\nEnd Host'),
                         ('Grid/sgmg.sh','exec /bin/sgmg run'),('Grid/SGMGCONFIG.record.cfg','{"hostTypes":[]}'),
                         ('grid/TKGrid/grid.hosts','worker'),('launch.sas','proc lasr;'),
                         ('js.conf','JS_HOST=node'),('Web/WebServer/conf/swo.conf','BalancerMember https://node lbset=1')]:
        found=list(topology_markers('/Lev1/'+filename,raw.encode()))
        assert found, filename
        for value,_ in found:
            observed(b,filename,KEY,value)
    result=axes(Resolver(b,{}))
    assert result['grid_provider']=='DUAL_UNVERIFIED' and result['lasr_mode']=='DISTRIBUTED_LASR'
    assert 'process_manager' in result['sources'] and result['metadata_ha_mode']=='UNKNOWN'
    for i,source in enumerate(b['sources']):
        source['package']['path']=str(i)
    assert axes(Resolver(b,{}))['grid_provider']=='UNKNOWN'


def test_shared_submount_and_package_boundary():
    bundles=[]
    for host in ('a','b'):
        b=dict(sources=[],facts=[])
        observed(b,'command:df','system.storage',[dict(mount_point='/shared',source='srv:/vol',filesystem_type='nfs4'),
                  dict(mount_point='/shared/local',source='/dev/vdb',filesystem_type='ext4')],host,host)
        for path in ('/shared/Lev1/config','/shared/local/config'):
            observed(b,path,'example','x',host,host)
        bundles.append(b)
    rows=shared_files(bundles)
    assert [(r['relative_path'],len(r['observations'])) for r in rows]==[('Lev1/config',2)]
    bundles[1]['sources'][1]['package']['path']='other'
    assert not shared_files(bundles)


def test_scopes_and_dense_preview():
    from tests.test_sas94_architecture import model, example
    facts=[]
    for i in [1,2]:
        facts.extend(dict(key='configuration.'+key,value=value,source={'source_id':str(i)}) for key,value in
                     [('SAS_HOME',f'/home{i}'),('CONFIGURATION_DIRECTORY','/c'),('CONFIGURATION_LEVEL',f'Lev{i}')])
    assert [(r['sas_home_id'],r['lev_id']) for r in installation_scopes(facts,'node')]==[('/home1','/c/Lev1'),('/home2','/c/Lev2')]
    mapping=deepcopy(model(example()))
    mapping['hosts'][0]['web_instances']=[{'value':f'/web/instance{i}'} for i in range(7)]
    assert Image.open(BytesIO(diagram_png(mapping))).format=='PNG'


def test_repeated_capture_names_never_supply_missing_cluster_markers():
    b=dict(sources=[],facts=[])
    for fname,text in [('metadataConfig.xml','<config><Server host="a"/><Server host="b"/><Server host="c"/></config>'),
                       ('SASMeta/MetadataServer/sasv9_nocluster.cfg','-config /opt/sas.cfg'),
                       ('Web/WebAppServer/X_2/setenv.sh','JVM_OPTS="$JVM_OPTS -Dcom.sas.server.isclustered=true"'),
                       ('launch.sas','libname app sasiola startserver=yes;')]:
        for v,_ in topology_markers('/Lev1/'+fname,text.encode()):
            observed(b,fname,KEY,v)
    result=axes(Resolver(b,{}))
    assert (result['metadata_ha_mode'],result['was_clustering_mode'],result['lasr_mode'])==('CLUSTERED','CLUSTERING_CONFIGURED','SMP_LASR')
    b['sources'][1]['package']['sha256']='c'*64
    assert axes(Resolver(b,{}))['metadata_ha_mode']=='UNKNOWN'


def test_modest_page_overflow_reflows_once(monkeypatch):
    from app.platforms.sas94 import physical_diagram as diagram
    monkeypatch.setattr(diagram, '_installation_plan', lambda *_:{
        'size':(1600,2000), 'cards':[(0,10,1600,1990)],'shapes':[], 'labels':[]})
    page,=diagram.render_pages({'hosts':[]})
    assert page['plan']['size']==(1600,1900)
    assert page['plan']['font_size']>=28


def test_process_manager_daemon_requires_verified_executable():
    b=dict(sources=[],facts=[])
    observed(b,'command:ps','system.processes',[{'name':'jfd','executable':None}])
    assert axes(Resolver(b,{}))['process_manager']=='UNKNOWN'
    b['facts'][0]['value'][0]['executable']='/grid/pm/bin/jfd'
    assert axes(Resolver(b,{}))['process_manager']=='OBSERVED'
