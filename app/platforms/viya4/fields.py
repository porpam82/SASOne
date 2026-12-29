"""Human labels, stable internal keys and the DOCX's fixed field order."""
from ...questionnaire import Field


FIELDS = [
    Field('customer.name', 'Nome do cliente', 'Instalação'),
    Field('document.solution_name', 'Solução SAS', 'Instalação'),
    Field('document.author', 'Autor do relatório', 'Instalação', optional=True),
    Field('engagement.start_date', 'Data de início da instalação', 'Instalação', 'As datas da recolha não são datas da instalação.', input_type='date'),
    Field('engagement.end_date', 'Data de fim da instalação', 'Instalação', input_type='date'),
    Field('software.order_number', 'Número da encomenda SAS', 'Instalação'),
    Field('software.version', 'Cadence e versão Viya', 'Instalação'),
    Field('software.products', 'Produtos contratados', 'Instalação', 'Selecione um ou mais produtos conhecidos, ou introduza cada produto numa linha.', multiline=True, input_type='multiselect'),
    Field('document.distribution', 'Distribuição do documento', 'Documento', 'Uma linha por destinatário: Cliente | SAS | Parceiro.', True, True),
    Field('engagement.customer_personnel', 'Intervenientes do cliente', 'Intervenientes', 'Uma pessoa por linha: Nome | Função.', True, True),
    Field('engagement.sas_personnel', 'Intervenientes SAS', 'Intervenientes', 'Uma pessoa por linha: Nome | Função.', True, True),
    Field('engagement.issues_encountered', 'Incidentes encontrados', 'Incidentes e suporte', 'Pode deixar vazio se não tiver incidentes a indicar.', True, True),
    Field('engagement.resolved_issues', 'Incidentes resolvidos', 'Incidentes e suporte', optional=True, multiline=True),
    Field('engagement.outstanding_issues', 'Incidentes pendentes', 'Incidentes e suporte', optional=True, multiline=True),
    Field('engagement.support_cases', 'Casos de suporte SAS', 'Incidentes e suporte', 'Um caso por linha: Data | Número | Descrição | Estado. Pode deixar vazio.', True, True),
    Field('cluster.tenancy', 'Cluster partilhado ou dedicado', 'Cluster'),
    Field('cluster.infrastructure_as_code', 'Infraestrutura gerida como código', 'Cluster', 'Sim, não ou não aplicável.', input_type='boolean'),
    Field('cluster.infrastructure_as_code_owner', 'Responsável pela infraestrutura como código', 'Cluster', depends_on=('cluster.infrastructure_as_code', 'Yes')),
    Field('deployment.operator_used', 'Utilização do SAS Deployment Operator', 'Cluster', 'A presença de outros operators não confirma este método.', input_type='select'),
    Field('deployment.namespace', 'Namespace Viya', 'Cluster'),
    Field('cluster.availability_zone_scope', 'Zonas de disponibilidade', 'Cluster'),
    Field('deployment.application_exposure', 'Acesso público ou privado às aplicações', 'Cluster', input_type='select'),
    Field('deployment.sas_work', 'SAS Work', 'Armazenamento', 'Indique diretório no contentor e armazenamento associado, quando conhecidos.'),
    Field('deployment.sas_util', 'SAS Util', 'Armazenamento'),
    Field('deployment.cas_disk_cache', 'CAS Disk Cache', 'Armazenamento'),
    Field('identity.provider', 'Fornecedor de identidade', 'Identidade', input_type='select'),
    Field('identity.authentication_methods', 'Métodos de autenticação', 'Identidade', 'Por exemplo LDAP ou SAML. SCIM é aprovisionamento, não login.', input_type='select'),
    Field('security.ingress_tls_certificate', 'Certificado TLS de entrada', 'Segurança', 'Apenas metadados do certificado; não introduza a chave privada.'),
    Field('security.tls_mode', 'Modo TLS', 'Segurança', input_type='select'),
    Field('deployment.kubernetes_deployment_account', 'Conta usada no deployment Kubernetes', 'Cluster'),
    Field('identity.ldap.type', 'Tipo de diretório LDAP', 'LDAP', input_type='select'),
    Field('identity.ldap.host', 'Servidor LDAP', 'LDAP', input_type='hostname'),
    Field('identity.ldap.port', 'Porta LDAP', 'LDAP'),
    Field('identity.ldap.protocol', 'Protocolo LDAP', 'LDAP', input_type='select'),
    Field('identity.ldap.bind_user_dn', 'Binding User DN', 'LDAP'),
    Field('identity.ldap.users_base_dn', 'Users Base DN', 'LDAP'),
    Field('identity.ldap.groups_base_dn', 'Groups Base DN', 'LDAP'),
    *[Field('urls.' + key, label, 'URLs', input_type='url') for key, label in [
        ('visual_analytics', 'SAS Visual Analytics'), ('landing', 'SAS Landing'),
        ('environment_manager', 'SAS Environment Manager'), ('studio', 'SAS Studio'),
        ('information_catalog', 'SAS Information Catalog'), ('model_studio', 'SAS Model Studio'),
        ('model_manager', 'SAS Model Manager'), ('theme_designer', 'SAS Theme Designer'),
        ('opensearch_dashboards', 'OpenSearch Dashboards'), ('grafana', 'Grafana')]],
    Field('deployment.server', 'Máquina de deployment', 'Deployment', input_type='hostname'),
    Field('deployment.directory', 'Diretório de deployment', 'Deployment'),
    Field('deployment.custom_configurations', 'Configurações adicionais e respetiva justificação', 'Deployment', optional=True, multiline=True),
]
WEB_CONTEXT_FIELDS = [
    Field('software.deployed_components', 'Componentes SAS no Kubernetes', 'Instalação', optional=True, multiline=True),
    Field('customer.website', 'Site oficial do cliente', 'Instalação', optional=True),
    Field('deployment.environment', 'Ambiente', 'Instalação', optional=True),
]
# These fields remain in the evidence/report model, but are never manual portal questions.
# Their values must come from the collected sources.
PORTAL_EXCLUDED_KEYS = frozenset({
    'identity.provider', 'identity.authentication_methods',
    'deployment.sas_work', 'deployment.cas_disk_cache',
    'security.ingress_tls_certificate',
    'urls.opensearch_dashboards', 'urls.grafana',
})
QUESTIONNAIRE_FIELDS = tuple(f for f in FIELDS if f.key not in PORTAL_EXCLUDED_KEYS)
BY_KEY = {f.key: f for f in [*FIELDS, *WEB_CONTEXT_FIELDS]}
# The template order differs from the form grouping.
CLUSTER_KEYS = ['cluster.tenancy','cluster.infrastructure_as_code','cluster.infrastructure_as_code_owner',
 'deployment.operator_used','deployment.namespace','cluster.availability_zone_scope','deployment.application_exposure',
 'deployment.sas_work','deployment.sas_util','deployment.cas_disk_cache','identity.provider','identity.authentication_methods',
 'security.ingress_tls_certificate','security.tls_mode','deployment.kubernetes_deployment_account']
LDAP_KEYS = [f.key for f in FIELDS if f.group == 'LDAP']
URL_KEYS = [f.key for f in FIELDS if f.group == 'URLs']

# These are questionnaire choices, never defaults for an installation.
CHOICES = {
    'cluster.tenancy': ('Shared', 'Dedicated'),
    'cluster.infrastructure_as_code': ('Yes', 'No'),
    'cluster.infrastructure_as_code_owner': ('SAS', 'Customer', 'Partner'),
    'deployment.operator_used': ('SAS Deployment Operator', 'SAS Orchestration Deployment', 'Kubectl Commands'),
    'deployment.application_exposure': ('Private', 'Public', 'Both'),
    'identity.provider': ('LDAP', 'SCIM'),
    'identity.authentication_methods': ('LDAP', 'Kerberos', 'OIDC', 'SAML', 'PAM', 'SAS 9.4'),
    'security.ingress_tls_certificate': ('HTTPS - Internal Certificate', 'HTTPS - Customer Certificate', 'None'),
    'security.tls_mode': ('Front-Door TLS', 'Full-Stack TLS', 'No TLS'),
    'identity.ldap.protocol': ('LDAP', 'LDAPS', 'LDAP + StartTLS'),
    'identity.ldap.type': ('Active Directory', 'OpenLDAP', '389 Directory Server'),
}
ROLE_CHOICES = ('SAS Architect', 'SAS Administrator', 'Platform Administrator',
                'Kubernetes Administrator', 'DevOps Engineer', 'Project Manager',
                'Technical Lead', 'Security Engineer', 'Support Engineer', 'Other')
TABLE_SCHEMAS = {
    'document.distribution': {'columns': ('Customer', 'SAS', 'Partner'), 'kind': 'distribution'},
    'engagement.customer_personnel': {'columns': ('Name', 'Role/Title'), 'kind': 'personnel'},
    'engagement.sas_personnel': {'columns': ('Name', 'Role/Title'), 'kind': 'personnel'},
    # SAS 9.4 uses the template's contact vocabulary. Keep the Viya
    # questionnaire names above for backwards compatibility.
    'engagement.customer_contacts': {'columns': ('Name', 'Role/Title'), 'kind': 'personnel'},
    'engagement.sas_contacts': {'columns': ('Name', 'Role/Title'), 'kind': 'personnel'},
    'document.distribution_history': {'columns': ('Recipient', 'Version', 'Date'), 'kind': 'distribution_history'},
    'engagement.support_cases': {'columns': ('Date', 'Case', 'Description', 'Status'), 'kind': 'support_cases'},
}
ENGLISH = {
    'document.distribution': ('Document distribution', ''),
    'engagement.customer_personnel': ('Customer personnel', ''),
    'engagement.sas_personnel': ('SAS personnel', ''),
    'engagement.support_cases': ('SAS technical support cases', ''),
    'customer.name': ('Customer name', ''),
    'deployment.environment': ('Environment', 'Select the environment for this installation.'),
    'document.solution_name': ('SAS solution', 'Use the solution name explicitly supplied for this installation.'),
    'document.author': ('Report author', ''),
    'engagement.start_date': ('Installation start date', 'Collection dates are not installation dates.'),
    'engagement.end_date': ('Installation end date', ''),
    'software.order_number': ('SAS order number', ''),
    'software.version': ('Viya cadence and version', ''),
    'software.products': ('Products included in the SAS software order', 'One product per line. Component inventory is not proof of licensing.'),
    'engagement.issues_encountered': ('Issues encountered', 'Leave blank if you have no information to supply.'),
    'engagement.resolved_issues': ('Resolved issues', ''),
    'engagement.outstanding_issues': ('Outstanding issues', ''),
    'cluster.tenancy': ('Shared or Dedicated Kubernetes cluster', 'Select an option.'),
    'cluster.infrastructure_as_code': ('Infrastructure as Code (IaC)', 'Select an option.'),
    'cluster.infrastructure_as_code_owner': ('Infrastructure as Code (IaC) owner', ''),
    'deployment.operator_used': ('Deployment Operator', 'Select the deployment method or enter another value.'),
    'deployment.namespace': ('Viya namespace', ''),
    'cluster.availability_zone_scope': ('Node pools availability zone', 'Enter the number of availability zones.'),
    'deployment.application_exposure': ('Application exposure', 'Select Private, Public or Both. A Yes/No answer is insufficient.'),
    'deployment.sas_work': ('SAS Work', 'Specify the configured directory and backing storage. A volume root is not the session WORK path.'),
    'deployment.sas_util': ('SAS Util', 'Specify the effective UTILLOC configuration and backing storage.'),
    'deployment.cas_disk_cache': ('CAS Disk Cache', 'Specify the configured directory and backing storage.'),
    'identity.provider': ('Identity provider', ''),
    'identity.authentication_methods': ('Authentication methods', 'For example LDAP or SAML. SCIM is provisioning, not login.'),
    'security.ingress_tls_certificate': ('Ingress TLS certificate', 'Certificate metadata only. Do not include a private key.'),
    'security.tls_mode': ('TLS mode', ''),
    'deployment.kubernetes_deployment_account': ('Kubernetes deployment account', ''),
    'identity.ldap.type': ('LDAP directory type', ''),
    'identity.ldap.host': ('LDAP host', ''),
    'identity.ldap.port': ('LDAP port', ''),
    'identity.ldap.protocol': ('LDAP protocol', 'Select an option.'),
    'identity.ldap.bind_user_dn': ('Binding User DN', ''),
    'identity.ldap.users_base_dn': ('Users Base DN', ''),
    'identity.ldap.groups_base_dn': ('Groups Base DN', ''),
    'deployment.server': ('Deployment server', ''),
    'deployment.directory': ('Deployment directory', ''),
    'deployment.custom_configurations': ('Custom configurations and justification', ''),
}
ENGLISH.update({f.key: (f.label, 'Supply an explicitly verified application URL.') for f in FIELDS if f.group == 'URLs'})
