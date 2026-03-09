import os
import sys

import psycopg2
from psycopg2.extras import RealDictCursor

PG_DSN = os.getenv("PG_DSN", "postgresql://root:root@127.0.0.1:5432/ibkr_agent")

CHECKS = [
    ("orphan_event_links", """
        select count(*)::int as c
        from public.event_evidence l
        left join public.events e on e.event_id = l.event_id
        where e.event_id is null
    """, 0),
    ("orphan_evidence_links", """
        select count(*)::int as c
        from public.event_evidence l
        left join public.evidence ev on ev.evidence_id = l.evidence_id
        where ev.evidence_id is null
    """, 0),
    ("orphan_evidence_events", """
        select count(*)::int as c
        from public.evidence ev
        left join public.events e on e.event_id = ev.event_id
        where e.event_id is null
    """, 0),
    ("mismatch_evidence_event", """
        select count(*)::int as c
        from public.event_evidence l
        join public.evidence ev on ev.evidence_id = l.evidence_id
        where ev.event_id <> l.event_id
    """, 0),
]

INFO_QUERIES = [
    ("trailing_slash_dupes", """
        select
          regexp_replace(canonical_url, '/+$', '') as canon_no_slash,
          count(*)::int as n,
          array_agg(event_id) as event_ids
        from public.events
        where canonical_url is not null and canonical_url <> ''
        group by regexp_replace(canonical_url, '/+$', '')
        having count(*) > 1
        order by n desc
        limit 20
    """),
]

def one(conn, sql):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql)
        return dict(cur.fetchone())

def all_(conn, sql):
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute(sql)
        return [dict(r) for r in cur.fetchall()]

def main():
    print("PG_DSN:", PG_DSN)
    failed = False
    with psycopg2.connect(PG_DSN) as conn:
        print("\n=== HARD CHECKS (must be 0) ===")
        for name, sql, expected in CHECKS:
            c = one(conn, sql)["c"]
            ok = (c == expected)
            print(f"{name}: {c} (expected {expected}) -> {'OK' if ok else 'FAIL'}")
            if not ok:
                failed = True

        print("\n=== INFO (investigate if non-empty) ===")
        for name, sql in INFO_QUERIES:
            rows = all_(conn, sql)
            print(f"{name}: rows={len(rows)}")
            for r in rows[:10]:
                print(r)

    if failed:
        print("\nFAILED: consistency checks failed.")
        sys.exit(2)

    print("\nOK: consistency checks passed.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
