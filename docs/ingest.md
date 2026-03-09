
---

## Ingest Result Counters Semantics

`POST /ingest/rss-json` returns an `IngestResultOut`:

* `run_id` (uuid): unique identifier for this ingest invocation (for logging/correlation).
* `events_inserted` (int): number of **new rows inserted** into `public.events`.
* `events_skipped` (int): number of items whose event **already existed** (dedup hit), so no new `events` row was inserted.
* `evidence_inserted` (int): number of **new rows inserted** into `public.evidence`.
* `links_created` (int): number of **new association rows inserted** into `public.event_evidence` (event↔evidence links).
* `event_ids` (uuid[]): per-item resolved **DB-real** event IDs used for linking/writing.
* `evidence_ids` (uuid[]): newly created (or resolved) evidence IDs for this run.

### Per-item Processing Model

For each input item:

1. Compute `canonical_url` from `url` (tracking params removed, fragment removed, host normalized, trailing slash normalized, etc.).
2. Compute `dedup_key` (stable rule: guid > canonical_url > title+published_bucket+source, depending on implementation).
3. Upsert Event:

   * If `dedup_key` not present: insert a new `events` row → counts as `events_inserted += 1`.
   * If `dedup_key` already exists: fetch existing `event_id` → counts as `events_skipped += 1`.
4. Insert Evidence (current behavior: “snapshot mode”):

   * Insert a new `evidence` row each ingest run (with a new `evidence_id`), typically differing by `retrieved_at`.
   * Counts as `evidence_inserted += 1` per item.
   * (If evidence idempotency is enabled later, this counter may be `< items`.)
5. Create Link:

   * Insert into `event_evidence(event_id, evidence_id)` with `ON CONFLICT DO NOTHING` (or protected by unique index).
   * Counts as `links_created += 1` only when a new link row is actually inserted.

### Idempotency Notes

* **Event idempotency** is guaranteed by `UNIQUE(events.dedup_key)` plus upsert logic. Re-ingesting identical items should NOT create new events.
* **Evidence idempotency** depends on chosen strategy:

  * Snapshot mode (current): each run inserts new evidence rows → evidence grows over time.
  * Idempotent mode (optional): evidence insertion uses a unique key (e.g., `(url_canonical, content_hash, published_at)`) and upserts → repeated ingest may result in `evidence_inserted = 0`.
* **Link idempotency** is guaranteed by `UNIQUE(event_evidence(event_id, evidence_id))`. Re-linking the same pair should not increase `links_created`.

### Interpreting Common Counter Patterns

* **Fully duplicated input (re-ingest same feed in snapshot mode)**
  `events_inserted=0, events_skipped=N, evidence_inserted=N, links_created=N`
* **New events (first ingest)**
  `events_inserted=N, events_skipped=0, evidence_inserted=N, links_created=N`
* **Mixed (some new, some existing)**
  `events_inserted=k, events_skipped=N-k, evidence_inserted=N, links_created=N`

### Consistency Guarantees

* `event_ids` MUST be DB-real `events.event_id` values (never “locally generated but not persisted” IDs).
* Each `evidence_id` returned must be linkable via `event_evidence`.
* `events_inserted + events_skipped` should equal the number of successfully processed items (unless partial-failure behavior is introduced; if so, add `items_failed`).

