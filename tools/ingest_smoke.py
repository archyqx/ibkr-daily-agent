# tools/ingest_full_smoke.py
import os
import json
import copy
import uuid
from typing import Any, Dict, List, Optional, Tuple

import requests
import psycopg2
from psycopg2.extras import RealDictCursor


BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:8001")
ENDPOINT = f"{BASE_URL}/ingest/rss-json"
SAMPLE_PATH = os.getenv("SAMPLE_PATH", "samples/rss_sample.json")

# 你可以直接用 docker-compose 的连接串（按你实际改）
# 例如：postgresql://postgres:postgres@127.0.0.1:5432/ibkr
PG_DSN = os.getenv(
    "PG_DSN",
    "postgresql://root:root@127.0.0.1:5432/ibkr_agent",
)
 
def assert_items_out_semantics(resp: dict, expected_n: int):
    items_out = resp.get("items_out")
    if items_out is None:
        raise AssertionError("[P1] items_out missing from response")

    if len(items_out) != expected_n:
        raise AssertionError(f"[P1] items_out length mismatch: {len(items_out)} != {expected_n}")

    created_n = sum(1 for x in items_out if x.get("event_created") is True)
    skipped_n = sum(1 for x in items_out if x.get("event_created") is False)

    if created_n != resp.get("events_inserted"):
        raise AssertionError(f"[P1] event_created True count {created_n} != events_inserted {resp.get('events_inserted')}")
    if skipped_n != resp.get("events_skipped"):
        raise AssertionError(f"[P1] event_created False count {skipped_n} != events_skipped {resp.get('events_skipped')}")

    event_ids_set = set(resp.get("event_ids") or [])
    for x in items_out:
        if x.get("event_id") not in event_ids_set:
            raise AssertionError(f"[P1] items_out.event_id not in response event_ids: {x.get('event_id')}")
        if not isinstance(x.get("canonical_url"), str):
            raise AssertionError(f"[P1] canonical_url must be str: {type(x.get('canonical_url'))}")



def load_items() -> List[Dict[str, Any]]:
    with open(SAMPLE_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    if isinstance(data, list):
        return data
    return data["items"]


def post_items(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    r = requests.post(ENDPOINT, json={"items": items}, timeout=30)
    print("HTTP", r.status_code)
    if r.status_code != 200:
        print(r.text)
    r.raise_for_status()
    return r.json()


def db_one(sql: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    with psycopg2.connect(PG_DSN) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or {})
            row = cur.fetchone()
            return dict(row) if row else {}


def db_all(sql: str, params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    with psycopg2.connect(PG_DSN) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(sql, params or {})
            rows = cur.fetchall()
            return [dict(r) for r in rows]


def counts() -> Dict[str, int]:
    return {
        "events": db_one("select count(*)::int as c from public.events")["c"],
        "evidence": db_one("select count(*)::int as c from public.evidence")["c"],
        "event_evidence": db_one("select count(*)::int as c from public.event_evidence")["c"],
    }


def print_resp(tag: str, resp: Dict[str, Any]) -> None:
    print(f"\n=== {tag} ===")
    print("run_id:", resp.get("run_id"))
    print("events_inserted:", resp.get("events_inserted"), "events_skipped:", resp.get("events_skipped"))
    print("evidence_inserted:", resp.get("evidence_inserted"), "links_created:", resp.get("links_created"))
    print("event_ids:", resp.get("event_ids"))
    print("evidence_ids:", resp.get("evidence_ids"))


def assert_response_event_ids_exist(resp: Dict[str, Any]) -> None:
    ids = resp.get("event_ids") or []
    if not ids:
        # 允许空，但你的 ingest 正常应该返回 3 个
        print("[WARN] response.event_ids is empty")
        return

    rows = db_all(
        "select event_id from public.events where event_id = any(%(ids)s::uuid[])",
        {"ids": ids},
    )
    found = {str(r["event_id"]) for r in rows}
    missing = [eid for eid in ids if str(eid) not in found]
    if missing:
        raise AssertionError(f"[P0] response includes event_ids NOT in DB public.events: {missing}")


def assert_stable_event_ids(resp1: Dict[str, Any], resp2: Dict[str, Any]) -> None:
    a = resp1.get("event_ids") or []
    b = resp2.get("event_ids") or []
    if a != b:
        raise AssertionError(
            "[P0] event_ids changed between two identical payload runs.\n"
            f"run1={a}\nrun2={b}\n"
            "This usually means the 'dedup hit / skipped' branch is returning a freshly generated UUID "
            "instead of fetching existing event_id by dedup_key."
        )


def make_new_event_variant(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Force at least one new event. We change URL + title + guid so dedup_key should differ."""
    new_items = copy.deepcopy(items)
    force = str(uuid.uuid4())
    new_items[0]["url"] = new_items[0]["url"] + ("&" if "?" in new_items[0]["url"] else "?") + f"force_new={force}"
    new_items[0]["title"] = new_items[0]["title"] + f" (variant {force[:8]})"
    new_items[0]["guid"] = force
    return new_items


def make_canonicalization_items(base_item: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Create URL variants that should canonicalize to same URL if canonicalize() is implemented well."""
    base = copy.deepcopy(base_item)
    url = base["url"]

    out = []
    # 1) add utm params
    i1 = copy.deepcopy(base)
    i1["url"] = url + ("&" if "?" in url else "?") + "utm_source=x&utm_medium=y&utm_campaign=z"
    out.append(i1)

    # 2) add fragment
    i2 = copy.deepcopy(base)
    i2["url"] = url + "#section"
    out.append(i2)

    # 3) trailing slash toggle
    i3 = copy.deepcopy(base)
    i3["url"] = url.rstrip("/") + "/"
    out.append(i3)

    return out


def fetch_db_event_ids_for_sample_titles(titles: List[str]) -> List[str]:
    rows = db_all(
        "select event_id from public.events where title = any(%(t)s::text[]) order by event_time desc",
        {"t": titles},
    )
    return [str(r["event_id"]) for r in rows]


def evidence_chain_for_event(event_id: str, limit: int = 20) -> List[Dict[str, Any]]:
    return db_all(
        """
        select
          e.evidence_id,
          e.retrieved_at,
          e.published_at,
          e.source_name,
          e.source_type,
          e.cred_tier,
          e.domain,
          e.url,
          e.url_canonical,
          e.content_hash
        from public.event_evidence l
        join public.evidence e on e.evidence_id = l.evidence_id
        where l.event_id = %(eid)s::uuid
        order by e.retrieved_at desc
        limit %(lim)s
        """,
        {"eid": event_id, "lim": limit},
    )


def main() -> None:
    items = load_items()
    titles = [it.get("title") for it in items if it.get("title")]

    print("BASE_URL:", BASE_URL)
    print("ENDPOINT:", ENDPOINT)
    print("SAMPLE_PATH:", SAMPLE_PATH)
    print("PG_DSN:", PG_DSN)

    before = counts()
    print("\nDB counts BEFORE:", before)

    # RUN1 same payload
    r1 = post_items(items)
    print_resp("RUN1 (same payload)", r1)
    assert_response_event_ids_exist(r1)
    assert_items_out_semantics(r1, expected_n=len(items))

    after1 = counts()
    print("DB counts AFTER RUN1:", after1)

    # RUN2 identical payload (this should be stable on event_ids)
    r2 = post_items(items)
    print_resp("RUN2 (same payload again)", r2)
    assert_response_event_ids_exist(r2)
    assert_stable_event_ids(r1, r2)

    after2 = counts()
    print("DB counts AFTER RUN2:", after2)
    if after2["events"] != after1["events"]:
        raise AssertionError(f"[P1] events count changed on duplicate ingest: {after1['events']} -> {after2['events']}")
    if after2["evidence"] != after1["evidence"]:
        raise AssertionError(f"[P1] evidence count changed on duplicate ingest: {after1['evidence']} -> {after2['evidence']}")
    if after2["event_evidence"] != after1["event_evidence"]:
        raise AssertionError(
            f"[P1] event_evidence count changed on duplicate ingest: {after1['event_evidence']} -> {after2['event_evidence']}"
        )

    # RUN3 force new event
    r3 = post_items(make_new_event_variant(items))
    print_resp("RUN3 (force new event)", r3)
    after3 = counts()
    print("DB counts AFTER RUN3:", after3)

    # RUN4 canonicalization variants - ideally these dedup to the same existing event
    canon_items = make_canonicalization_items(items[0])
    r4 = post_items(canon_items)
    print_resp("RUN4 (canonicalization URL variants)", r4)
    assert_response_event_ids_exist(r4)

    # Show evidence chain for the 3 sample titles (best effort)
    db_event_ids = fetch_db_event_ids_for_sample_titles(titles)
    if not db_event_ids:
        # fallback pick any 3
        db_event_ids = [str(r["event_id"]) for r in db_all("select event_id from public.events limit 3")]

    print("\n=== Evidence chains (latest 10 each) ===")
    for eid in db_event_ids[:3]:
        chain = evidence_chain_for_event(eid, limit=10)
        print(f"\nEvent {eid}: evidence rows={len(chain)}")
        for row in chain:
            print(
                f"- evidence_id={row['evidence_id']} retrieved_at={row['retrieved_at']} "
                f"published_at={row['published_at']} domain={row['domain']} url_canonical={row['url_canonical']}"
            )

    print("\nDONE")


if __name__ == "__main__":
    main()
