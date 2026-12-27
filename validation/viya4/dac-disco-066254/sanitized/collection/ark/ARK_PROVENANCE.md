# SAS Viya ARK provenance

- Repository: `https://github.com/sassoftware/viya-ark.git`
- Commit: `ee4d130ed0f11ba456980e1b5756952ddbe60373`
- Playbook: `playbooks/deployment-report/viya-deployment-report.yml`
- Execution: **not performed**.
- The deployment directory is a Kubernetes/DaC deployment and contains no SAS Ansible inventory with `sas_all` host groups.
- The only inventory found on the server is an infrastructure inventory for Kubernetes, NFS, jump and PostgreSQL hosts. It is not a SAS Viya host inventory and contains restricted credentials. It was not used, copied, logged or included in artifacts.
- ARK requires a valid SAS host inventory and `become` access to SAS hosts. Constructing one from Kubernetes node data would invent unsupported host relationships.
- No ARK HTML or JSON was created.
