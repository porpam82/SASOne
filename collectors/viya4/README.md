# SAS Viya 4 Collector v1.0.0-preview

Use a configured kubectl or OpenShift oc context and Python 3.9 or later.
This preview is ready for live cluster field verification. It reads resource
metadata and storage declarations in one namespace, plus node information.
Five individual sas-bootstrap-config reads from sas-consul-server-0 request
LDAP host, port, bind DN and base DNs. RBAC denials are listed in the manifest.

The TGZ contains bounded projections. Kubernetes environment secrets, Secret
objects, route certificates, JWT signatures and raw project files are excluded.
Licence projections are unsigned metadata. A fixed SOURCE_DATE_EPOCH (Unix
seconds) makes repeated archives reproducible for identical source data.
Optional project site.yaml projection requires PyYAML. See QUICKSTART.md.
