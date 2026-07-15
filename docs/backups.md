# Backups runbook

## Postgres

Use the managed provider's automated snapshots + on-demand snapshot before risky migrates.

Restore drill (staging):

1. Snapshot current staging DB.
2. Restore to a disposable instance.
3. Point a throwaway API at the restored URL; run `/health/ready` + smoke tests.
4. Destroy disposable instance.

## Object storage

Enable versioning on the staging/prod bucket. Immutable artifacts rely on content hashes;
soft-deleted objects remain until retention grace elapses.

## Demo data

Fictional demo rows are not production backups; recreate with `make demo-seed`.
