# Privacy model

Research-use platform. **No HIPAA / GDPR certification claims.**

## Data classes

| Class | Examples | Handling |
|-------|----------|----------|
| Account | Email, display name, org membership | Org-scoped; audited |
| Scientific content | Candidates, evidence, matrices | Org-isolated; content-hashed artifacts |
| Generated model output | Simulation matrices | Labeled `generated`; provenance required |
| Operational logs | Request IDs, timings | Redact secrets; no raw matrices |

## LLM / third parties

- Uploaded data is **not** sent to an LLM by default.
- `LLM_ENABLED` requires explicit `LLM_DATA_USE_APPROVED`.
- Only minimized, aggregated, permitted payloads may leave the trust boundary.

## Account data

- Email, display name, issuer/subject external identities, org membership.
- Session metadata may include hashed user-agent; IP hashing optional and privacy-sensitive.
- Do not persist full ID tokens.
- Invitation plaintext tokens shown once; stored hashed.
