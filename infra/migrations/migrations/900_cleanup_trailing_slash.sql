BEGIN;

-- 1) 统一 evidence.url_canonical：去掉尾斜杠（仅对 http(s) 且以 / 结尾）
UPDATE public.evidence
SET url_canonical = regexp_replace(url_canonical, '/+$', '')
WHERE url_canonical ~ '^https?://'
  AND url_canonical ~ '/+$';

-- 2) 找到“去掉尾斜杠后相同”的 canonical_url 组，并尝试把 evidence 统一链接到同一个 event
-- 规则：同一个 canon_no_slash 下，如果存在多个 event_id：
--   - 我们选 evidence 数量最多的 event_id 作为“主 event”
--   - 其余 event_id 的 links 迁移到主 event
WITH norm AS (
  SELECT
    evidence_id,
    event_id,
    regexp_replace(url_canonical, '/+$', '') AS canon_no_slash
  FROM public.evidence
  WHERE url_canonical IS NOT NULL
),
event_counts AS (
  SELECT canon_no_slash, event_id, count(*) AS n
  FROM norm
  GROUP BY canon_no_slash, event_id
),
winner AS (
  SELECT DISTINCT ON (canon_no_slash)
    canon_no_slash,
    event_id AS winner_event_id
  FROM event_counts
  ORDER BY canon_no_slash, n DESC, event_id
),
to_move AS (
  SELECT
    n.evidence_id,
    n.event_id AS old_event_id,
    w.winner_event_id AS new_event_id
  FROM norm n
  JOIN winner w USING (canon_no_slash)
  WHERE n.event_id <> w.winner_event_id
)
-- 2a) 迁移 event_evidence 链接：旧 event -> winner event
INSERT INTO public.event_evidence (id, event_id, evidence_id)
SELECT gen_random_uuid(), new_event_id, evidence_id
FROM to_move
ON CONFLICT (event_id, evidence_id) DO NOTHING;

-- 2b) 删除旧链接（只删 event_evidence，不删 evidence）
DELETE FROM public.event_evidence ee
USING to_move m
WHERE ee.event_id = m.old_event_id
  AND ee.evidence_id = m.evidence_id;

COMMIT;
