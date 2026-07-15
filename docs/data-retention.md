# Data retention

Retention hooks for artifacts and projects. **Not** a legal hold or HIPAA retention schedule.

## Principles

- Scientific artifacts are immutable by default.
- Soft-delete first; hard-delete only after grace period (`DefaultRetentionPolicy`, default 30 days).
- Deletion workflow hooks: `hss_api.services.deletion.DefaultDeletionWorkflow`.
- Demo data (`FICTIONAL_DEMO_LIVER_v1`) is deletable via `make demo-reset`.

## Operators

| Action | Mechanism |
|--------|-----------|
| Archive project | `ProjectRepository.archive` |
| Request project deletion | Deletion workflow (soft-delete required before purge) |
| Artifact hard delete | Retention policy `may_delete` gate |
| Demo wipe | `make demo-reset` |

## Scheduled purge

Automated purge jobs are not yet wired; operators must run retention evaluation explicitly until a worker job is added.
