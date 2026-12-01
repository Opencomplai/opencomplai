## Opencomplai Compliance Scan

| Field | Value |
|-------|-------|
| Result | `control_fail` |
| System | `pack-golden-sys` |
| Commit | `unresolved` |
| Signed | `no (unsigned artifact)` |
| Failed controls | `OWASP_LLM_TOP10: 7 requirement(s)` |

### OWASP Top 10 for LLM Applications (2025) (beta, not an audit, certification or legal assessment)

| Requirement | Title | Status | Evidence |
|-------------|-------|--------|----------|
| OWASP_LLM_TOP10:LLM01 | Prompt injection controls | missing | ai_red_team_report |
| OWASP_LLM_TOP10:LLM02 | Sensitive information disclosure controls | missing | secret_scanning_config |
| OWASP_LLM_TOP10:LLM03 | Model and component supply chain integrity | missing | ai_supply_chain_pins |
| OWASP_LLM_TOP10:LLM04 | Data and model poisoning defences | missing | data_provenance_sheet |
| OWASP_LLM_TOP10:LLM06 | Limits on what the model can do | missing | human_oversight_construct |
| OWASP_LLM_TOP10:LLM09 | Misinformation and over-reliance controls | missing | evaluation_evidence |
| OWASP_LLM_TOP10:LLM10 | Request, size and spend limits | missing | rate_limiting_config |
