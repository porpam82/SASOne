# Consul redaction report

The Consul read was executed with `kubectl exec` in read-only mode against `config/SASLogon`. Raw output was captured only in process memory and was not persisted. Keys matching passwords, secrets, tokens, credentials, cookies, certificates, private keys or bind credentials were omitted or replaced with `[CONFIGURADO — VALOR OMITIDO POR SEGURANÇA]`. No raw Consul output is suitable for DOCX, PDF or PNG publication.
