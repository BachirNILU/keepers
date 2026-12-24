# 5. People approve every write

**Context.** A tool that rewrites a photographer's files or sends their work to a client without
asking will not be trusted, however good its suggestions.

**Decision.** Keepers never modifies originals. XMP sidecars are written only when the owner
clicks Save; AI descriptions are saved only when approved; an export for a client is refused
until the client has chosen. Decisions, saves, approvals, client choices and exports are logged
with who did them.

**Consequences.** One extra click per step, in exchange for trust and an audit trail (shown under
Quality). Agreement is measured only on decisions the photographer made themselves, because
suggestions accepted in bulk would agree with themselves.
