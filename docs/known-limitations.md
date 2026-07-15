# Known limitations

Explicit residual risks and deferred capabilities. This is **not** a compliance attestation.

## Scientific

- Pathway enrichment is hypothesis support, never toxicity proof.
- `msp-v1` prioritization weights are provisional; score ≠ clinical toxicity probability.
- Approved-augmented observed+generated pooling is unavailable by design.
- OOD / uncertainty abstention uses transparent heuristics, not a calibrated Bayesian EIV.
- Local fixture pathway sets are synthetic; live Reactome/enrichment providers are stubs.
- Demo citations use `example.invalid` placeholders.

## Platform

- Rate limiting is in-process (not distributed).
- Prometheus/Sentry backends are abstracted; production wiring is deployment-specific.
- Cookie-session CSRF is required for production OIDC (`CSRF_PROTECTION_READY=true`); DEVELOPMENT mode still uses Bearer headers.
- Full Temporal / distributed worker orchestration is deferred; MVP uses PostgreSQL jobs + optional inline execute for dev/test.
- Single-cell analysis is out of scope for this MVP.
- Live Reactome/HGNC enrichment in REAL_ANALYSIS still uses the scientific package’s current providers (local/fixture pathways where configured).
- Interactive `AUTH_PROVIDER=static_token` retired; `LEGACY_STATIC_SERVICE_TOKEN_ENABLED` is non-production only and scheduled for removal after staging OIDC soak.
- OIDC Identity Provider choice is deployment-specific; CI uses an in-repo fake OIDC provider (never production).
- Account linking for pre-OIDC users requires invitation acceptance or explicit admin link — no auto-bind on unverified email.
- Filesystem object storage is refused in production; staging/prod require S3-compatible storage.

## Process residual risks (adversarial)

Users may ignore caveats; verbal overclaims outside the product; operator mis-mapping under curated ontologies; unguarded `print` of secrets bypassing structlog redaction.

## Compliance

Human Safety Simulator does **not** claim HIPAA, GxP, SOC 2, or similar certifications.
