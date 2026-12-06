# High-risk acceptance

A system that classifies as high-risk fails `check` with exit `1` until someone records that they have seen
that classification. This page describes the mechanism: a signed record in the repository, bound to the
manifest. It makes no statement about what an acceptance means in law; the statement in the record is free
text the signer writes.

## The record

[`opencomplai accept`](../cli/accept.md) writes one JSON file under `.opencomplai/acceptances/`, named for
the system and the record type (`<system_id>.<record_type>.json`), and you commit it. Four record types exist
and share the same signing and fingerprint rules:

| Record type | Written by | Read by |
|---|---|---|
| `classification_acceptance` | `accept` | `check`: clears `EU_AIA_ART6_HIGH_RISK`. This page. |
| `trap_approval` | `accept --trap-approval --change-context ...` | `check`: honoured only with a valid acceptance. |
| `art_6_3_exemption` | `accept --exemption` | The Art. 49 row of the gap report, and the opt-in `check --require-exemption-record` gate. |
| `classification_proposal_confirmation` | `accept --proposal classification-proposal.json` | `check --scan`: a confirmed proposal for an undeclared area counts as a `major` scan discrepancy. |

There is one active record per system and type; running `accept` again replaces the file and git history keeps
the old one.

| Field | Role |
|---|---|
| `manifest_fingerprint` | Ties the record to the manifest it was written for. |
| `accepted_by`, `statement` | What the signer typed. Neither may be empty. |
| `accepted_at` | UTC time of the command. |
| `public_key`, `key_id` | The signer's public key and its `sha256:` id. |
| `signature` | Ed25519 over every other field, under its own signing domain. |

`check` reads the record from the repository and never from your home directory, so it works on a fresh CI
runner.

To write one, run this from the repository root, then commit the file it prints:

```bash
opencomplai accept --manifest system-manifest.json --accepted-by "Head of Compliance" --statement "Reviewed the Annex III classification on 1 December."
git add .opencomplai/acceptances && git commit -m "Record high-risk classification acceptance"
```

`accept` needs the signing key from `opencomplai init` (or `SIGNING_KEY_PRIVATE`) and exits `2` without one,
and for a prohibited (Art. 5) system. Check the effect with `opencomplai check --manifest system-manifest.json`:
a valid record prints `Accepted high-risk classification (record ...)` on stderr.

## Bound to the manifest

The fingerprint covers the manifest's watched fields: intended purpose, model architecture, high-risk
presumption, training data description, operator role and roles, human oversight, and the checker session's
Art. 6(3) grounds when it has any. Edit one of them and the record is `stale`; the classification fails again
until someone reviews the change and runs `accept` again. Other fields, such as the Annex IV text fields, do
not make a record stale.

## What it changes

A valid record stops `EU_AIA_ART6_HIGH_RISK` counting as a failed control. That is all it removes.

- Any EU AI Act row that is `missing` still fails the check, and its article id is listed instead
  (`Art. 9`, `Art. 11` and so on; see [Control codes](control-codes.md#article-ids-after-an-acceptance)). Run
  `opencomplai gaps` to see why each is missing and `opencomplai recommend` for a template to start from.
- `EU_AIA_ART6_PROFILING` is a separate rule and is **not** cleared. A purpose in a profiling area
  (recruitment, credit scoring and the like) fails both codes, so in 0.17.0 and 0.18.0 `check` keeps exiting `1` for it even
  with a valid record. See [Control codes](control-codes.md#eu_aia_art6_profiling).
- With a valid record, `EU_AIA_ART6_PROFILING` not failing and no missing rows, `check` exits `0`.
- A trap approval is honoured only together with a valid acceptance, and only for the same change context.

## What it never changes

| Case | Result |
|---|---|
| Article 5 (prohibited practice) | Exit `3`, whatever the record. `accept` refuses a prohibited system. |
| Article 25 trap | Exit `4` and the halt, unless a valid trap approval for the same change context sits alongside a valid acceptance. An approval alone is not honoured. |
| Validation failures and every other failed control | Unchanged. |
| A record that is stale, unsigned, tampered, untrusted, mismatched or malformed | The classification still fails, with a warning naming the state. |

The full table is in [Exit codes](../cli/exit-codes.md#high-risk-acceptance).

## Who signed it

The record carries its own public key, so anyone can check it was not altered after signing. That does not
show who the signer is. Authority comes from git: who may merge the file, for example through CODEOWNERS.
To pin the signers you trust, set `OPENCOMPLAI_TRUSTED_KEY_IDS` to a comma-separated list of `key_id`
values; a record signed by any other key is `untrusted`.

!!! note "Mechanism only"
    An acceptance acknowledges the Art. 6 classification. It does not state that the system is compliant
    and it removes no other obligation. The record's metadata is flagged `confidence: medium` and
    `needs_founder_review: true` in its source.
