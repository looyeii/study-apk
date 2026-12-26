-- One statement for WorkBuddy's migrate mode. All DDL and grants commit together.
DO $install$
BEGIN
  CREATE TABLE public.course_practice_events (
    owner_id text NOT NULL,
    sequence_id bigint GENERATED ALWAYS AS IDENTITY,
    event_id text NOT NULL,
    payload jsonb NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (owner_id, sequence_id),
    UNIQUE (owner_id, event_id)
  );
  ALTER TABLE public.course_practice_events ENABLE ROW LEVEL SECURITY;
  REVOKE ALL ON public.course_practice_events FROM PUBLIC, anon, authenticated;
  CREATE POLICY practice_owner ON public.course_practice_events
    USING (owner_id = auth.uid()::text) WITH CHECK (owner_id = auth.uid()::text);

  CREATE FUNCTION public.course_practice_sync(p_owner text, p_after bigint, p_events jsonb)
  RETURNS jsonb LANGUAGE plpgsql VOLATILE SECURITY DEFINER
  SET search_path = pg_catalog, pg_temp AS $sync$
  DECLARE
    uid text := auth.uid()::text;
    item jsonb;
    batch jsonb;
    next_id bigint;
    more boolean;
  BEGIN
    IF uid IS NULL OR uid = '' OR uid IS DISTINCT FROM p_owner THEN
      RAISE EXCEPTION 'account mismatch' USING ERRCODE = '42501';
    END IF;
    IF p_after IS NULL OR p_after < 0 OR jsonb_typeof(p_events) IS DISTINCT FROM 'array'
       OR jsonb_array_length(p_events) > 100 OR octet_length(p_events::text) > 4194304 THEN
      RAISE EXCEPTION 'invalid practice batch' USING ERRCODE = '22023';
    END IF;
    -- Serialize commits for this account so a reader cannot skip a late commit.
    PERFORM pg_advisory_xact_lock(hashtextextended('course-practice:' || uid, 0));
    FOR item IN SELECT value FROM jsonb_array_elements(p_events) LOOP
      IF jsonb_typeof(item) IS DISTINCT FROM 'object'
         OR coalesce(item->>'id','') !~ '^[A-Za-z0-9-]{1,100}$'
         OR coalesce(length(item->>'bank'),0) NOT BETWEEN 1 AND 220
         OR coalesce(item->>'kind','') NOT IN ('legacy','change','reset','position')
         OR coalesce(length(item->>'question'),0) NOT BETWEEN 1 AND 512
         OR jsonb_typeof(item->'fields') IS DISTINCT FROM 'object'
         OR octet_length(item::text) > 2097152 THEN
        RAISE EXCEPTION 'invalid practice event' USING ERRCODE = '22023';
      END IF;
      INSERT INTO public.course_practice_events(owner_id,event_id,payload)
        VALUES(uid,item->>'id',item) ON CONFLICT (owner_id,event_id) DO NOTHING;
      IF NOT FOUND AND NOT EXISTS (
        SELECT 1 FROM public.course_practice_events
        WHERE owner_id=uid AND event_id=item->>'id' AND payload=item
      ) THEN
        RAISE EXCEPTION 'event id collision' USING ERRCODE = '22023';
      END IF;
    END LOOP;
    WITH page AS (
      SELECT sequence_id, payload, sum(octet_length(payload::text)) OVER (ORDER BY sequence_id) AS bytes
      FROM public.course_practice_events WHERE owner_id=uid AND sequence_id>p_after
      ORDER BY sequence_id LIMIT 100
    )
    SELECT coalesce(jsonb_agg(payload ORDER BY sequence_id),'[]'::jsonb),
           coalesce(max(sequence_id),p_after)
      INTO batch,next_id FROM page WHERE bytes <= 4194304;
    SELECT EXISTS(SELECT 1 FROM public.course_practice_events WHERE owner_id=uid AND sequence_id>next_id)
      INTO more;
    RETURN jsonb_build_object('version',1,'cursor',next_id,'events',batch,'more',more);
  END
  $sync$;
  REVOKE ALL ON FUNCTION public.course_practice_sync(text,bigint,jsonb) FROM PUBLIC, anon;
  GRANT EXECUTE ON FUNCTION public.course_practice_sync(text,bigint,jsonb) TO authenticated;
END
$install$;
