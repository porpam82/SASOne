# FINAL ACCEPTANCE AUDIT

Versão auditada: `revision-mapping-v2` em `/opt/viya4-validation/final-document/revision-mapping-v2`.

## Escopo e método

Foram comparados o template atual, o DOCX final, o PDF, as 29 PNG, o provenance canónico, o ARK HTML/JSON, o TGZ sanitizado, a evidência Consul/LDAP sanitizada e os deployment assets. Não foram alterados código, template, fontes ou cluster.

## Tabela dos 50 campos

| Campo | Valor final no DOCX | Fonte | Classificação | Estado | Motivo quando vazio | Destaque amarelo | Risco ou defeito conhecido |
|---|---|---|---|---|---|---|---|
| `customer.name` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `document.solution_name` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `document.author` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.start_date` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `engagement.end_date` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `software.order_number` | 9D3W6Q | `CS0000000_20261227_121914.sanitized.tgz!versions/dac_order.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `software.version` | Long-Term Support 2026.09 RELEASE 20261224.1798150949175 | `CS0000000_20261227_121914.sanitized.tgz!versions/dac_cadence.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `software.products` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `document.distribution` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.customer_personnel` | [NÃO EVIDENCIADO] | `Provided by technician` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.sas_personnel` | [NÃO EVIDENCIADO] | `Provided by technician` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.issues_encountered` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.resolved_issues` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.outstanding_issues` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `engagement.support_cases` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `optional` | Campo opcional sem resposta explícita e sem fonte segura. | Sim | — |
| `cluster.tenancy` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `cluster.infrastructure_as_code` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `cluster.infrastructure_as_code_owner` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.operator_used` | DaC Github Project (SAS Deployment Operator) | `CS0000000_20261227_121914.sanitized.tgz!reports/kviya-report_dac.txt` | Fonte recolhida, revisão requerida | `review` | — | Sim | Valor observado, mas a fonte pede confirmação do método de deployment. |
| `deployment.namespace` | dac | `CS0000000_20261227_121914.sanitized.tgz!versions/dac_cadence.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `cluster.availability_zone_scope` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.application_exposure` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.sas_work` | sas-batch-pod-template: /opt/sas/viya/config/var → emptyDir<br>sas-compute-job-config: /opt/sas/viya/config/var → emptyDir<br>sas-connect-pod-template: /opt/sas/viya/config/var → emptyDir | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/json/podtemplates.json` | Fonte recolhida, revisão requerida | `review` | — | Sim | Mount declarado não prova o caminho efetivo da sessão SAS Work. |
| `deployment.sas_util` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.cas_disk_cache` | /cas/cache → emptyDir | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/json/casdeployments.json` | Fonte recolhida, revisão requerida | `review` | — | Sim | Mount declarado não prova a configuração efetiva CAS_DISK_CACHE. |
| `identity.provider` | LDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Sim | — |
| `identity.authentication_methods` | LDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Sim | — |
| `security.ingress_tls_certificate` | Customer Provided | `CS0000000_20261227_121914.sanitized.tgz!reports/kviya-report_dac.txt` | Fonte recolhida, revisão requerida | `review` | — | Sim | A fonte indica Customer Provided, sem metadados seguros completos do certificado. |
| `security.tls_mode` | full-stack | `CS0000000_20261227_121914.sanitized.tgz!reports/kviya-report_dac.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `deployment.kubernetes_deployment_account` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `identity.ldap.type` | OpenLDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Sim | — |
| `identity.ldap.host` | ldap-svc | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `identity.ldap.port` | 389 | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `identity.ldap.protocol` | LDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `identity.ldap.bind_user_dn` | [VALOR OMITIDO POR SEGURANÇA] | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte sanitizada, valor omitido | `redacted` | — | Sim | O DN está corretamente omitido. Não é uma ausência de recolha. |
| `identity.ldap.users_base_dn` | ou=people,dc=example,dc=com | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `identity.ldap.groups_base_dn` | ou=groups,dc=example,dc=com | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.visual_analytics` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASVisualAnalytics | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.landing` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASLanding | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.environment_manager` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASEnvironmentManager | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.studio` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASStudio | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.information_catalog` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASInformationCatalog | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.model_studio` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASModelStudio | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.model_manager` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASModelManager | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.theme_designer` | https://dac.osk-ing-disco-066254.gelenable.sas.com/SASThemeDesigner | `viya_deployment_report_data_2026-12-27T12_27_10.json` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `urls.opensearch_dashboards` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `urls.grafana` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.server` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `deployment.directory` | /home/cloud-user/project/deploy/dac-working/disco-066254-oss/dac | `CS0000000_20261227_121914.sanitized.tgz!.get-k8s-info/get-k8s-info.log / DEPLOYPATH` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `deployment.custom_configurations` | site-config/sitedefault.yaml<br>site-config/vdm/generators/customer-provided-merge-sas-certframe-configmap.yaml<br>site-config/vdm/generators/ingress-input.yaml<br>site-config/vdm/generators/openldap-bootstrap-config.yaml<br>site-config/vdm/generators/sas-shared-config.yaml<br>site-config/vdm/resources/openldap.yaml<br>site-config/vdm/resources/sas-deployment-buildinfo.yaml<br>site-config/vdm/transformers/cas-add-nfs-mount.yaml<br>site-config/vdm/transformers/cas-auto-restart.yaml<br>site-config/vdm/transformers/compute-server-add-nfs-mount.yaml<br>site-config/vdm/transformers/default-dataserver-transformer.yaml<br>site-config/vdm/transformers/launcher-nfs-mount.yaml<br>site-config/vdm/transformers/openldap.yaml<br>site-config/vdm/transformers/sas-storageclass.yaml | `CS0000000_20261227_121914.sanitized.tgz!assets/site-config/` | Fonte recolhida e extraída | `observed` | — | Não | — |

## Verificações específicas

### Quatro campos que requerem validação

1. `deployment.operator_used` — valor observado, mas a fonte exige confirmação do método. As fontes atuais não fornecem essa confirmação independente.
2. `deployment.sas_work` — há mounts `emptyDir`, mas não há prova do caminho efetivo da sessão SAS Work.
3. `deployment.cas_disk_cache` — há mount declarado, mas não há prova da configuração efetiva `CAS_DISK_CACHE`.
4. `security.ingress_tls_certificate` — há indicação `Customer Provided`, mas não há metadados seguros completos para fechar a validação.

Nenhum dos quatro pode ser resolvido completamente pelas fontes já recolhidas sem uma evidência adicional autorizada. Nenhum valor foi inventado.

### Campos sem evidência

Os 23 campos com estado `missing` ou `optional` estão marcados como `[NÃO EVIDENCIADO]` no DOCX. A contagem é 15 `missing` mais 8 `optional`.

### Defaults e conteúdo do template

- Não foi encontrado `No incidents were reported.` no DOCX nem no PDF.
- Não foi encontrado `[AI-GENERATED — NEEDS REVIEW]` no DOCX, PDF ou PNG.
- Os placeholders e texto estático do template permanecem conteúdo de template. Não foram usados como evidência.
- O `order 9D3W6Q` é proveniente de `versions/dac_order.txt` no TGZ e não do template.

### Confidencialidade

- Não foi encontrado `[REDACTED]`, password, token, certificado privado ou chave privada no DOCX, PDF ou PNG.
- O `userDN` aparece somente como `[VALOR OMITIDO POR SEGURANÇA]` e está classificado como `redacted` no provenance.
- A evidência Consul usada é a versão sanitizada.

### URLs, PostgreSQL, LDAP, deployment path e customizações

- As oito URLs HTTPProxy principais estão presentes, normalizadas sem barra final, e usam o host `dac.osk-ing-disco-066254.gelenable.sas.com` do ConfigMap ARK. Cada uma tem fonte ARK JSON.
- O DOCX também contém URLs adicionais explicitamente encontradas em HTTPProxy. Não foram construídas URLs por nome de aplicação.
- PostgreSQL usa `kubernetes.dbInfo["sas-platform-postgres"]` e o resumo contém host, nome, porta e SSL.
- LDAP contém provider, método, tipo, host, porta, protocolo, users BaseDN e groups BaseDN.
- O deployment path é `/home/cloud-user/project/deploy/dac-working/disco-066254-oss/dac`. O hostname da máquina continua `[NÃO EVIDENCIADO]`.
- Customizações são uma lista de caminhos seguros em `site-config`. Ficheiros sensíveis foram excluídos.

### DOCX, PDF, PNG, campos e relações

- DOCX, PDF e PNG têm 29 páginas. As PNG foram geradas do PDF atual.
- O DOCX é um ZIP/XML válido. Relações documentais não apontam para destinos inválidos.
- Existem 75 pares de bookmarks e os IDs estão equilibrados.
- Existem campos TOC, PAGE e NUMPAGES. Não aparece `of 31`.
- A inspeção visual das PNG não encontrou páginas vazias. A primeira página é uma capa gráfica e a última contém o rodapé legal.
- Não foi possível confirmar paginação nativa, atualização nativa do TOC ou overflow no Microsoft Word porque Word nativo não está instalado.

### Diferenças entre artefactos e provenance

- O provenance canónico lista corretamente as quatro fontes de entrada e os seus hashes, mas não inclui o hash final do DOCX, PDF ou PNG.
- `final-viya4-report.provenance.json` e o ficheiro auxiliar `provenance.json` não são idênticos. O auxiliar foi produzido numa execução anterior. As diferenças são principalmente a normalização deduplicada das URLs.
- `content-provenance.json` também não tem o mesmo número de entradas do provenance canónico. É um artefacto auxiliar de execução anterior, não uma prova byte-a-byte do DOCX final.
- Correção mínima necessária antes de uma aceitação final seria regenerar e substituir os artefactos auxiliares para que todos apontem para o mesmo DOCX final e registar hashes dos outputs. Esta correção não foi aplicada.

## Decisão final

**BLOCKED BY SPECIFIC DEFECTS**

Bloqueios concretos: quatro campos permanecem em revisão, a aceitação nativa do Word não foi executada e os artefactos auxiliares de provenance não estão sincronizados com o provenance canónico do DOCX final. A revisão do proprietário continua necessária.

### Defeito de apresentação adicional

`identity.provider`, `identity.authentication_methods` e `identity.ldap.type` são valores observados, mas as células aparecem com destaque amarelo porque as notas de validação foram colocadas na mesma célula. A regra de apresentação exige amarelo apenas para campos sem evidência. A correção mínima é separar a nota sem destacar o valor observado. Esta correção não foi aplicada.
