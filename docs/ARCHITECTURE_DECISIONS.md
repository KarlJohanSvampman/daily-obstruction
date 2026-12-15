# Architecture decisions

## ADR-001: Conflict is the primary editorial aggregate
A conflict is a persistent entity. Source articles and individual developments are associated with it. This supports longitudinal coverage analysis and avoids treating every RSS item as a separate event.

## ADR-002: Media attention is not newsworthiness
Coverage counts and editorial significance are stored and calculated separately. Their comparison may suggest editorial opportunities, but neither score determines the other.

## ADR-003: Preserve provenance
Original article metadata and URLs are retained. Research facts and generated editorial claims must carry source provenance, retrieval dates and uncertainty metadata.

## ADR-004: Historical assessments are immutable records
New analyses create new dated assessment records. They do not overwrite prior assessments, allowing readers and editors to understand how conclusions changed as evidence developed.

## ADR-005: Human-readable, auditable pipeline
Each pipeline stage should record status, inputs, outputs, errors, model/configuration version and timestamps. Human overrides should be auditable.
