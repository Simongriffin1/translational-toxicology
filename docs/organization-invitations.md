# Organization invitations

Invitations are org-scoped, hashed one-time tokens with expiry.

Acceptance requires an authenticated user whose **verified** email matches the invitation (casefold). Replay / cross-org misuse / email mismatch fail closed.

Admins: `POST /organizations/{id}/invitations`, revoke, member list, role change, remove, disable.
