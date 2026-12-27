# get-k8s-info provenance

- Repository: `https://github.com/sascommunities/technical-support-code.git`
- Commit: `204bf4a84029d6b42ccf41ad76d0cdc585260ddd`
- Tool: `fact-gathering/get-k8s-info-vk/get-k8s-info.sh`
- Reported version: `get-k8s-info v1.8.13`
- Help syntax was read before any execution attempt.
- Execution: **not performed**. Static audit found `kubectl exec ... rm -f`, `kubectl exec -it`, and a prompt allowing container restart. This violates the required read-only audit gate.
- Intended cluster: context `kubernetes-admin@disco-066254-oss`, namespace `dac`, deployment path `/home/cloud-user/project/deploy/dac-working/disco-066254-oss/dac`.
