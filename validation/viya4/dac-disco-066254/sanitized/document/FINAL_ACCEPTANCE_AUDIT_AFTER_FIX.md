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
| `identity.provider` | LDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `identity.authentication_methods` | LDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `security.ingress_tls_certificate` | Customer Provided | `CS0000000_20261227_121914.sanitized.tgz!reports/kviya-report_dac.txt` | Fonte recolhida, revisão requerida | `review` | — | Sim | A fonte indica Customer Provided, sem metadados seguros completos do certificado. |
| `security.tls_mode` | full-stack | `CS0000000_20261227_121914.sanitized.tgz!reports/kviya-report_dac.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
| `deployment.kubernetes_deployment_account` | [NÃO EVIDENCIADO] | `—` | Sem fonte segura | `missing` | Nenhuma fonte segura recolhida comprova este campo. | Sim | — |
| `identity.ldap.type` | OpenLDAP | `CS0000000_20261227_121914.sanitized.tgz!kubernetes/dac/exec/sas-consul-server-0/sas-consul-server_sas-bootstrap-config_kv_read.txt` | Fonte recolhida e extraída | `observed` | — | Não | — |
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

## Resultado pós-correção

### Correção LDAP

- `identity.provider`: `LDAP`, fonte mantida, destaque amarelo removido.
- `identity.authentication_methods`: `LDAP`, fonte mantida, destaque amarelo removido.
- `identity.ldap.type`: `OpenLDAP`, fonte mantida, destaque amarelo removido.
- `userDN`: continua como `[VALOR OMITIDO POR SEGURANÇA]`.
- Não existem passwords, tokens, certificados privados, chaves privadas ou `[REDACTED]` no DOCX, PDF ou PNG.

### Proveniência única

- Execução: `revision-mapping-v2-regenerated-20261227T193648.058952+0000`.
- `final-viya4-report.provenance.json` e `provenance.json` são byte-a-byte idênticos.
- `content-provenance.json` usa o mesmo `execution_id`, timestamp, recolha, fontes e lista de 31 outputs.
- Os outputs são o DOCX final, o PDF final e 29 PNGs. Todos têm SHA-256 completo.
- `MANIFEST.sha256` foi reconstruído depois da geração e contém 40 entradas da revisão atual.
- A revisão anterior foi preservada fora do caminho ativo em `revision-mapping-v2-pre-regeneration/`. Não foi eliminada evidência original.

### Validações finais

- Testes direcionados: **54 passed**.
- DOCX ZIP/XML válido.
- 26 relações documentais verificadas.
- 75 bookmarks de início e 75 de fim, com IDs equilibrados.
- DOCX, PDF e PNG têm 29 páginas.
- Destaques amarelos permanecem nos campos desconhecidos ou em revisão. Os três valores LDAP observados não têm destaque amarelo.
- Não existem defaults de incidentes nem o marcador `[AI-GENERATED — NEEDS REVIEW]`.
- Os quatro campos pendentes continuam com `Needs validation` e não foram inventados.
- Microsoft Word nativo não está disponível. A paginação e atualização nativa do TOC continuam como limitação de validação, sem defeito de conteúdo identificado.

## Decisão final

**READY FOR OWNER REVIEW**

A decisão indica que os dois defeitos identificados na auditoria anterior foram corrigidos. A aceitação final continua dependente da revisão manual do proprietário e da limitação declarada de Microsoft Word nativo.
