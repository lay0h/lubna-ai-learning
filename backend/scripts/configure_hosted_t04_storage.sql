\set ON_ERROR_STOP on

-- Create the private labna-team-t04 bucket before applying these policies.
-- Supply the UUID of its dedicated, pre-provisioned Supabase Auth reader.
BEGIN;

SELECT set_config('lubna.t04_storage_reader_uid', :'reader_uid', true);

DO $policy$
DECLARE
    reader_uid uuid := current_setting('lubna.t04_storage_reader_uid')::uuid;
    bucket_name text := 'labna-team-t04';
    reader text := format('coalesce(auth.uid() = %L::uuid, false)', reader_uid);
    reviewed_objects text := $$name IN (
        'reviewed-v2/final_config_v2.json',
        'reviewed-v2/research_corpus.draft.jsonl',
        'reviewed-v2/document_ids.json',
        'reviewed-v2/document_vectors.npy'
    )$$;
    other_objects text := format('bucket_id <> %L AND NOT %s', bucket_name, reader);
    other_buckets text := format('id <> %L AND NOT %s', bucket_name, reader);
BEGIN
    IF NOT EXISTS (SELECT 1 FROM auth.users WHERE id = reader_uid) THEN
        RAISE EXCEPTION 'Provision the dedicated T04 reader first';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM storage.buckets WHERE id = bucket_name AND NOT public)
       OR 2 <> (
           SELECT count(*) FROM pg_class
           WHERE oid IN ('storage.objects'::regclass, 'storage.buckets'::regclass)
             AND relrowsecurity
       ) THEN
        RAISE EXCEPTION 'Create the private labna-team-t04 bucket with Storage RLS first';
    END IF;

    -- Limit this reader and bucket even when unrelated Storage policies are broad.
    EXECUTE format(
        'CREATE POLICY labna_team_t04_read_guard ON storage.objects AS RESTRICTIVE FOR SELECT TO PUBLIC
         USING (CASE WHEN %s THEN bucket_id = %L AND (%s) ELSE bucket_id <> %L END)',
        reader, bucket_name, reviewed_objects, bucket_name
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_insert_guard ON storage.objects AS RESTRICTIVE FOR INSERT TO PUBLIC
         WITH CHECK (%s)', other_objects
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_update_guard ON storage.objects AS RESTRICTIVE FOR UPDATE TO PUBLIC
         USING (%s) WITH CHECK (%s)', other_objects, other_objects
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_delete_guard ON storage.objects AS RESTRICTIVE FOR DELETE TO PUBLIC
         USING (%s)', other_objects
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_bucket_read_guard ON storage.buckets AS RESTRICTIVE FOR SELECT TO PUBLIC
         USING (CASE WHEN %s THEN id = %L AND NOT public ELSE id <> %L END)', reader, bucket_name, bucket_name
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_bucket_insert_guard ON storage.buckets AS RESTRICTIVE FOR INSERT TO PUBLIC
         WITH CHECK (%s)', other_buckets
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_bucket_update_guard ON storage.buckets AS RESTRICTIVE FOR UPDATE TO PUBLIC
         USING (%s) WITH CHECK (%s)', other_buckets, other_buckets
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_bucket_delete_guard ON storage.buckets AS RESTRICTIVE FOR DELETE TO PUBLIC
         USING (%s)', other_buckets
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_bucket_metadata ON storage.buckets FOR SELECT TO authenticated
         USING (id = %L AND NOT public AND %s)', bucket_name, reader
    );
    EXECUTE format(
        'CREATE POLICY labna_team_t04_object_read ON storage.objects FOR SELECT TO authenticated
         USING (bucket_id = %L AND %s AND (%s))', bucket_name, reader, reviewed_objects
    );
END;
$policy$;

COMMIT;
