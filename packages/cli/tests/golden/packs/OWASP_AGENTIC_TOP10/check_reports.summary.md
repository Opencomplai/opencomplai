## Opencomplai Compliance Scan

| Field | Value |
|-------|-------|
| Result | `control_fail` |
| System | `pack-golden-sys` |
| Commit | `unresolved` |
| Signed | `no (unsigned artifact)` |
| Failed controls | `OWASP_AGENTIC_TOP10: 6 requirement(s)` |

### OWASP Top 10 for Agentic Applications (2026) (beta, not an audit, certification or legal assessment)

| Requirement | Title | Status | Evidence |
|-------------|-------|--------|----------|
| OWASP_AGENTIC_TOP10:ASI01 | Agent goal hijack defences | missing | ai_red_team_report |
| OWASP_AGENTIC_TOP10:ASI02 | Tool use limits and logging | missing | rate_limiting_config |
| OWASP_AGENTIC_TOP10:ASI03 | Agent identity and privilege controls | missing | policy_access_control |
| OWASP_AGENTIC_TOP10:ASI04 | Agentic supply chain integrity | missing | ai_supply_chain_pins |
| OWASP_AGENTIC_TOP10:ASI09 | Human-agent trust safeguards | missing | human_oversight_construct |
| OWASP_AGENTIC_TOP10:ASI10 | Rogue agent detection and shutdown | missing | event_log_evidence |
