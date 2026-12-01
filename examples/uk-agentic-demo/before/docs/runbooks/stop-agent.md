# Stop the support agent

The support agent runs behind the OpenComplAI halt/approve/resume flow (`halt_state`).

1. Run `opencomplai halt --system-id uk-agentic-demo --reason "<why>"`.
2. The agent stops taking tool actions at its next step and hands the chat to a person.
3. To resume, an approver runs `opencomplai approve` and then `opencomplai resume`.

Last tested: 2026-11-20 (tabletop test in staging).
