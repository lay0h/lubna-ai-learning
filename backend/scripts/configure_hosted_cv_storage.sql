\set ON_ERROR_STOP on

-- Create the private labna-team-cv bucket through the Supabase dashboard.
-- Supply the UUIDs of two separately provisioned Supabase Auth users.
BEGIN;

SELECT set_config('lubna.cv_storage_runtime_uid', :'runtime_uid', true),
       set_config('lubna.cv_storage_operator_uid', :'operator_uid', true);

DO $policy$
DECLARE
    runtime_uid uuid := current_setting('lubna.cv_storage_runtime_uid')::uuid;
    operator_uid uuid := current_setting('lubna.cv_storage_operator_uid')::uuid;
    corpus_prefix text := 'datasets/lubna-interest-collections/2.0.0-candidate/%';
    model_pattern text := '^training-models/[0-9a-f-]{36}/[0-9a-f]{64}[.]joblib$';
    team_identity text;
    read_predicate text;
    insert_predicate text;
BEGIN
    IF runtime_uid = operator_uid OR (
        SELECT count(*) FROM auth.users WHERE id IN (runtime_uid, operator_uid)
    ) <> 2 THEN
        RAISE EXCEPTION 'Use two distinct, pre-provisioned storage identities';
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM storage.buckets WHERE id = 'labna-team-cv' AND NOT public
    ) OR 2 <> (
        SELECT count(*) FROM pg_class
        WHERE oid IN ('storage.objects'::regclass, 'storage.buckets'::regclass)
          AND relrowsecurity
    ) THEN
        RAISE EXCEPTION 'Create the private labna-team-cv bucket with Storage RLS first';
    END IF;

    team_identity := format(
        'coalesce(auth.uid() IN (%L::uuid, %L::uuid), false)', runtime_uid, operator_uid
    );
    read_predicate := format(
        'auth.uid() IN (%L::uuid, %L::uuid) AND (name LIKE %L OR name ~ %L)',
        runtime_uid, operator_uid, corpus_prefix, model_pattern
    );
    insert_predicate := format(
        '(auth.uid() = %L::uuid AND name LIKE %L) OR
         (auth.uid() IN (%L::uuid, %L::uuid) AND name ~ %L)',
        operator_uid, corpus_prefix, runtime_uid, operator_uid, model_pattern
    );

    -- Restrict this bucket and these service identities even if other rules are broad.
    EXECUTE format(
        'CREATE POLICY labna_team_cv_read_guard ON storage.objects AS RESTRICTIVE FOR SELECT TO PUBLIC
         USING (CASE WHEN %s THEN bucket_id = %L AND (%s) ELSE bucket_id <> %L END)',
        team_identity, 'labna-team-cv', read_predicate, 'labna-team-cv'
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_insert_guard ON storage.objects AS RESTRICTIVE FOR INSERT TO PUBLIC
         WITH CHECK (CASE WHEN %s THEN bucket_id = %L AND (%s) ELSE bucket_id <> %L END)',
        team_identity, 'labna-team-cv', insert_predicate, 'labna-team-cv'
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_no_update ON storage.objects AS RESTRICTIVE FOR UPDATE TO PUBLIC
         USING (bucket_id <> %L AND NOT (%s)) WITH CHECK (bucket_id <> %L AND NOT (%s))',
        'labna-team-cv', team_identity, 'labna-team-cv', team_identity
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_no_delete ON storage.objects AS RESTRICTIVE FOR DELETE TO PUBLIC
         USING (bucket_id <> %L AND NOT (%s))', 'labna-team-cv', team_identity
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_bucket_read_guard ON storage.buckets AS RESTRICTIVE FOR SELECT TO PUBLIC
         USING (CASE WHEN %s THEN id = %L ELSE id <> %L END)',
        team_identity, 'labna-team-cv', 'labna-team-cv'
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_bucket_insert_guard ON storage.buckets AS RESTRICTIVE FOR INSERT TO PUBLIC
         WITH CHECK (id <> %L AND NOT (%s))', 'labna-team-cv', team_identity
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_bucket_update_guard ON storage.buckets AS RESTRICTIVE FOR UPDATE TO PUBLIC
         USING (id <> %L AND NOT (%s)) WITH CHECK (id <> %L AND NOT (%s))',
        'labna-team-cv', team_identity, 'labna-team-cv', team_identity
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_bucket_delete_guard ON storage.buckets AS RESTRICTIVE FOR DELETE TO PUBLIC
         USING (id <> %L AND NOT (%s))', 'labna-team-cv', team_identity
    );

    EXECUTE format(
        'CREATE POLICY labna_team_cv_bucket_metadata ON storage.buckets FOR SELECT TO authenticated
         USING (id = %L AND NOT public AND (%s))', 'labna-team-cv', team_identity
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_object_read ON storage.objects FOR SELECT TO authenticated
         USING (bucket_id = %L AND (%s))', 'labna-team-cv', read_predicate
    );
    EXECUTE format(
        'CREATE POLICY labna_team_cv_object_insert ON storage.objects FOR INSERT TO authenticated
         WITH CHECK (bucket_id = %L AND (%s))', 'labna-team-cv', insert_predicate
    );
END;
$policy$;

COMMIT;
