# Consumer Duty agent assurance templates (beta)

!!! warning "Beta, pending review"
    These are starter documents of this project's own, written in plain product terms. They are not FCA text and have
    not been reviewed by a lawyer. Filling one in does not show that a firm meets any rule. Adapt each one to your firm,
    then attach it as the evidence for the matching row of the [UK FCA AI control library](uk-fca-ai-controls.md#consumer-duty-agent-assurance-beta)
    when you attest to it.

Each template names the row it supports. Replace every `<...>`, and delete a line that does not apply rather than leave
it blank.

## Disclosure (DIS-01)

```markdown
# AI disclosure: <agent name>

- Where the customer first sees that they are dealing with an AI system: <screen, message or call script>
- The wording shown: <copy of the notice>
- What the agent can and cannot do, as the customer is told: <summary>
- How the customer reaches a person: <route and opening hours>
- Last reviewed: <date> by <role>
```

## Consent (CON-01)

```markdown
# Customer agreement before the agent acts: <agent name>

- Actions that need the customer's agreement first: <list>
- How agreement is asked for: <screen or message>
- Where agreement is recorded: <system and field>
- What happens when the customer says no: <outcome>
- Last reviewed: <date> by <role>
```

## Misleading output (PRM-02)

```markdown
# Output screening: <agent name>

- What the agent tells customers that could mislead if wrong: <figures, benefits, limits, eligibility>
- How output is checked: <rules, a second model, a sampled human review>
- What happens to a flagged output: <held, corrected, escalated>
- How often the check is itself tested, and the last result: <interval, date, result>
- Where results are kept: <system>
- Last reviewed: <date> by <role>
```

## Vulnerable customers (OVR-03)

```markdown
# Handling a customer who may be vulnerable: <agent name>

- Signs the agent or its operators look for: <list>
- What the agent does when it sees one: <stop the action, offer a person, flag the case>
- Who takes over, and how quickly: <team, target time>
- Actions the agent must never carry on with once a sign is seen: <list>
- How handovers are recorded and reviewed: <system, interval>
- Last reviewed: <date> by <role>
```

## Complaints and redress (INC-02, INC-03)

```markdown
# Complaints and redress for AI-assisted decisions: <agent name>

- How a complaint about the agent's output is recognised: <route, tagging>
- How the complaint is linked to the decision record: <identifier>
- Who investigates, and how the root cause is fed back into the controls: <team, process>
- How a customer left worse off is put right: <who decides, how it is paid, how other customers are found>
- Where each case is recorded: <system>
- Last reviewed: <date> by <role>
```

## Outcome reporting (GOV-02)

```markdown
# Customer outcome reporting: <agent name>

- Outcomes measured: <list, for example complaints, escalations, reversals, abandoned journeys>
- What each is compared with: <intended outcome or baseline>
- Who receives the report and how often: <accountable senior owner, interval>
- What triggers action, and the last action taken: <threshold, date, change made>
- Last reviewed: <date> by <role>
```

The [agent register](../cli/agents.md#agents-register) can supply the owner, limits, human checkpoints and stop control
of the agent these templates describe.
