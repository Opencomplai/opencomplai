# Trivy last run

Point-in-time record of the release gate's vulnerability scan on the five service images. The release gate
(`.github/workflows/supply-chain.yml`) stays the authority; new CVEs appear later.

- Trivy version: 0.74.0 (`aquasec/trivy:0.74.0` container, same flags as the gate)
- Gate flags: `--exit-code 1 --ignore-unfixed --severity CRITICAL,HIGH --timeout 15m`
- Scan date: 2026-11-30 (all five)
- Build: `docker build --pull --no-cache -t opencomplai/<svc>:scan -f infra/docker/<svc>.Dockerfile .` (no cache, so the
  `apk upgrade` / `apt-get upgrade` layers pick up today's patched packages, as on a fresh CI runner)
- Scan: `trivy image --format table --exit-code 1 --ignore-unfixed --severity CRITICAL,HIGH --timeout 15m opencomplai/<svc>:scan` (exit 0 on all five)
- Change since the 2026-10 record: gateway-api carried `systeminformation` 5.33.15 (CVE-2026-116576, HIGH, fixed in
  5.33.16) through the optional OpenTelemetry host-metrics instrumentation; it is now pinned to 5.33.16 by a pnpm override
  in the root `package.json`. The base images are unchanged and still pinned by digest.
- No `.trivyignore`: nothing is suppressed. Every finding the gate reports is either fixed or filtered by `--ignore-unfixed`.

| service | image id | base digest | HIGH | CRITICAL |
|---|---|---|---|---|
| gateway-api | sha256:5932ba0ccb8c60e8376d6193c1884ce09c73ab507cbce04805ae2b2129a98b9c | sha256:ebfe2f90462722a7a4de65e91990e97fe0d401c70e0e762c5b53302f905ec1c1 | 0 | 0 |
| risk-engine | sha256:72919010048b1a567bb947eca6118e18ba03e946b3a5dba4ab39366c1db823bd | sha256:6f31d6e9ba2b0a787a3f81c37b004155b87b9efa1b771182bd550c1615745be5 | 0 | 0 |
| evidence-vault | sha256:aed36330fd9b1fe68b67db0a099968ea9844ef3c7949abce9a108aecb47ba92d | sha256:6f31d6e9ba2b0a787a3f81c37b004155b87b9efa1b771182bd550c1615745be5 | 0 | 0 |
| doc-generator | sha256:34859b9b67b127303f32b70231f42d0d43555b6cbe4e9742a3bcfff2b7ce0fef | sha256:6f31d6e9ba2b0a787a3f81c37b004155b87b9efa1b771182bd550c1615745be5 | 0 | 0 |
| egress-proxy | sha256:f68af93c551355a4bf00745b94601974f8df8c4bbfc9b7b04a649831e6a724e6 | sha256:6f31d6e9ba2b0a787a3f81c37b004155b87b9efa1b771182bd550c1615745be5 | 0 | 0 |