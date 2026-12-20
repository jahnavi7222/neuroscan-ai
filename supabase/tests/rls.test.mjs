// Applies the Supabase shim + all migrations + seed to an in-process Postgres (PGlite)
// and verifies row-level security behaviour for every role.
// Run: npm run test:db
import { test, before } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
import { PGlite } from '@electric-sql/pglite';
import { pgcrypto } from '@electric-sql/pglite/contrib/pgcrypto';
import { vector } from '@electric-sql/pglite-pgvector';

const here = dirname(fileURLToPath(import.meta.url));
const migrationsDir = join(here, '..', 'migrations');

const U = {
  admin: '00000000-0000-4000-8000-0000000000a1',
  doc1: '00000000-0000-4000-8000-0000000000d1',
  doc2: '00000000-0000-4000-8000-0000000000d2',
  pat1: '00000000-0000-4000-8000-0000000000b1',
  pat2: '00000000-0000-4000-8000-0000000000b2',
};
const SCAN = '11111111-1111-4111-8111-111111111111';

let db;

/** Run SQL as a given Supabase role / user. */
async function as(who, sql, params = []) {
  const role = who === 'anon' ? 'anon' : who === 'service' ? 'service_role' : 'authenticated';
  const sub = U[who] ?? '';
  await db.exec(`reset role; select set_config('request.jwt.claim.sub', '${sub}', false); set role ${role};`);
  try {
    if (params.length) return await db.query(sql, params);
    const results = await db.exec(sql); // allows multi-statement scripts
    return results[results.length - 1];
  } finally {
    await db.exec(`reset role; select set_config('request.jwt.claim.sub', '', false);`);
  }
}

async function rejects(promise, pattern) {
  await assert.rejects(promise, (err) => {
    if (pattern && !pattern.test(String(err.message))) {
      throw new Error(`unexpected error: ${err.message}`);
    }
    return true;
  });
}

before(async () => {
  db = await PGlite.create({ extensions: { pgcrypto, vector } });
  await db.exec(readFileSync(join(here, 'shim.sql'), 'utf8'));
  for (const f of readdirSync(migrationsDir).filter((f) => f.endsWith('.sql')).sort()) {
    await db.exec(readFileSync(join(migrationsDir, f), 'utf8'));
  }
  await db.exec(readFileSync(join(here, '..', 'seed.sql'), 'utf8'));

  // Users (postgres superuser simulates GoTrue inserting into auth.users).
  for (const [k, id] of Object.entries(U)) {
    await db.query(`insert into auth.users (id, email, raw_user_meta_data) values ($1, $2, $3)`, [
      id,
      `${k}@example.test`,
      JSON.stringify({ full_name: k, role: 'admin' }), // role metadata must be ignored
    ]);
  }
  await db.exec(`
    update public.profiles set role = 'admin' where id = '${U.admin}';
    update public.profiles set role = 'doctor' where id in ('${U.doc1}', '${U.doc2}');
    insert into public.doctors (profile_id, license_number) values ('${U.doc1}', 'TS-1'), ('${U.doc2}', 'TS-2');
  `);
});

test('sign-up creates a patient profile and ignores role metadata', async () => {
  const { rows } = await db.query(`select role from public.profiles where id = $1`, [U.pat1]);
  assert.equal(rows[0].role, 'patient');
});

test('patients cannot promote themselves', async () => {
  await rejects(as('pat1', `update public.profiles set role = 'admin' where id = '${U.pat1}'`), /permission denied|role/);
  await rejects(as('pat1', `select public.admin_set_role('${U.pat1}', 'admin')`), /admin only/);
  const r = await as('pat1', `update public.profiles set full_name = 'Pat One' where id = '${U.pat1}' returning full_name`);
  assert.equal(r.rows[0].full_name, 'Pat One');
});

test('doctor creates patient, gets auto-assigned, invite claim links login', async () => {
  const r = await as(
    'doc1',
    `insert into public.patients (full_name, invite_email, created_by, mmse_score, cdr_score)
     values ('Patient One', 'pat1@example.test', '${U.doc1}', 24, 0.5) returning id, mrn`
  );
  assert.match(r.rows[0].mrn, /^PT-\d{6}$/);
  const claimed = await as('pat1', `select public.claim_patient_record() as n`);
  assert.equal(claimed.rows[0].n, 1);
  const mine = await as('pat1', `select full_name from public.patients`);
  assert.deepEqual(mine.rows.map((x) => x.full_name), ['Patient One']);
  assert.equal((await as('pat2', `select * from public.patients`)).rows.length, 0);
  assert.equal((await as('doc2', `select * from public.patients`)).rows.length, 0);
  assert.equal((await as('admin', `select * from public.patients`)).rows.length, 1);
  assert.equal((await as('anon', `select * from public.model_versions`)).rows.length >= 0, true);
  await rejects(as('anon', `select * from public.patients`), /permission denied/);
});

test('only the care team uploads scans', async () => {
  const pid = (await db.query(`select id from public.patients limit 1`)).rows[0].id;
  const insertScan = (who, id) =>
    as(who, `insert into public.mri_scans (id, patient_id, uploaded_by, storage_path)
             values ('${id}', '${pid}', '${U[who]}', '${pid}/${id}.png')`);
  await rejects(insertScan('doc2', '22222222-2222-4222-8222-222222222222'), /row-level security/);
  await rejects(insertScan('pat1', '33333333-3333-4333-8333-333333333333'), /row-level security/);
  await insertScan('doc1', SCAN);
  assert.equal((await as('pat1', `select * from public.mri_scans`)).rows.length, 1);
  // storage: patient may read own original; other patient may not; doctor2 may not upload.
  await db.query(`insert into storage.objects (bucket_id, name) values ('mri-scans', $1)`, [`${pid}/${SCAN}.png`]);
  assert.equal((await as('pat1', `select name from storage.objects where bucket_id = 'mri-scans'`)).rows.length, 1);
  assert.equal((await as('pat2', `select name from storage.objects where bucket_id = 'mri-scans'`)).rows.length, 0);
  await rejects(
    as('doc2', `insert into storage.objects (bucket_id, name) values ('mri-scans', '${pid}/${SCAN}.png')`),
    /row-level security/
  );
  await rejects(
    as('doc1', `insert into storage.objects (bucket_id, name) values ('mri-scans', '../etc/passwd')`),
    /row-level security/
  );
});

test('results stay hidden from the patient until a doctor finalizes', async () => {
  const pid = (await db.query(`select id from public.patients limit 1`)).rows[0].id;
  const mv = (await db.query(`select id from public.model_versions where name = 'ensemble' and is_active`)).rows[0].id;
  // API (service role) writes prediction + draft report + derived image.
  await as('service', `
    insert into public.predictions (scan_id, model_version_id, predicted_class, confidence, probabilities, is_ensemble)
    values ('${SCAN}', '${mv}', 'VeryMildDemented', 0.81, '{"VeryMildDemented":0.81}', true);
    insert into public.reports (scan_id, ensemble_prediction_id, ai_summary)
    select '${SCAN}', id, 'AI summary' from public.predictions where scan_id = '${SCAN}';
    insert into storage.objects (bucket_id, name) values ('derived', '${pid}/${SCAN}/cam_ensemble.png');
    update public.mri_scans set status = 'completed', processed_at = now() where id = '${SCAN}';
  `);
  assert.equal((await as('pat1', `select * from public.predictions`)).rows.length, 0);
  assert.equal((await as('pat1', `select * from public.reports`)).rows.length, 0);
  assert.equal((await as('pat1', `select * from storage.objects where bucket_id = 'derived'`)).rows.length, 0);
  assert.equal((await as('doc1', `select * from public.reports`)).rows.length, 1);
  assert.equal((await as('doc2', `select * from public.reports`)).rows.length, 0);

  // Patient cannot edit; doctor2 cannot edit; doctor1 can and cannot overwrite AI output.
  assert.equal((await as('pat1', `update public.reports set doctor_findings = 'x' returning id`)).rows.length, 0);
  assert.equal((await as('doc2', `update public.reports set doctor_findings = 'x' returning id`)).rows.length, 0);
  const fin = await as('doc1', `
    update public.reports
       set status = 'finalized', final_class = 'VeryMildDemented', doctor_agrees = true,
           doctor_id = '${U.doc1}', doctor_findings = 'Mild hippocampal atrophy', ai_summary = 'tampered',
           analysis = '{"tampered": true}'
     returning ai_summary, analysis, finalized_at`);
  assert.equal(fin.rows[0].ai_summary, 'AI summary');
  assert.equal(fin.rows[0].analysis, null);
  assert.ok(fin.rows[0].finalized_at);

  assert.equal((await as('pat1', `select * from public.reports`)).rows.length, 1);
  assert.equal((await as('pat1', `select * from public.predictions`)).rows.length, 1);
  assert.equal((await as('pat1', `select * from storage.objects where bucket_id = 'derived'`)).rows.length, 1);
  assert.equal((await as('pat2', `select * from public.reports`)).rows.length, 0);
  await rejects(as('doc1', `update public.reports set doctor_findings = 'changed'`), /finalized reports/);

  const overview = await as('pat1', `select ai_class, report_status from public.v_patient_latest_result`);
  assert.equal(overview.rows[0].report_status, 'finalized');
  const audit = await db.query(`select action from public.audit_logs where entity_type <> 'profile' order by id`);
  assert.deepEqual(audit.rows.map((r) => r.action), ['prediction_created', 'report_finalized']);
  const roleChanges = await db.query(`select count(*)::int n from public.audit_logs where action = 'role_changed'`);
  assert.equal(roleChanges.rows[0].n, 3); // admin + 2 doctors promoted in setup
});

test('admin role management and stats', async () => {
  await rejects(as('doc1', `select public.admin_set_role('${U.pat2}', 'doctor')`), /admin only/);
  await as('admin', `select public.admin_set_role('${U.pat2}', 'doctor')`);
  const d = await db.query(`select 1 from public.doctors where profile_id = $1`, [U.pat2]);
  assert.equal(d.rows.length, 1);
  const stats = await as('admin', `select public.admin_stats() as s`);
  assert.equal(stats.rows[0].s.reports_finalized, 1);
  await rejects(as('doc1', `select public.admin_stats()`), /admin only/);
  assert.equal((await as('doc1', `select * from public.audit_logs`)).rows.length, 0);
});

test('usage caps and knowledge-base search', async () => {
  const bump = () => as('service', `select public.bump_usage('ip:abc', 'chat', 2) as ok`);
  assert.equal((await bump()).rows[0].ok, true);
  assert.equal((await bump()).rows[0].ok, true);
  assert.equal((await bump()).rows[0].ok, false);
  await rejects(as('pat1', `select public.bump_usage('x', 'chat', 100)`), /permission denied/);

  const vec = (i) => '[' + Array.from({ length: 384 }, (_, j) => (j === i ? 1 : 0)).join(',') + ']';
  await db.query(
    `insert into public.kb_documents (slug, title, category, source_name, source_url, content, content_sha256)
     values ('test-doc', 'Test', 'disease', 'Test', 'https://example.org', 'body', 'x')`
  );
  await db.query(
    `insert into public.kb_chunks (document_id, chunk_index, content, embedding, embedding_model)
     select id, 0, 'alpha', $1::extensions.vector, 'test' from public.kb_documents where slug = 'test-doc'
     union all
     select id, 1, 'beta', $2::extensions.vector, 'test' from public.kb_documents where slug = 'test-doc'`,
    [vec(0), vec(1)]
  );
  const hits = await as('anon', `select content, similarity from public.match_kb_chunks($1::extensions.vector, 5, 0.5)`, [vec(1)]);
  assert.deepEqual(hits.rows.map((r) => r.content), ['beta']);
});

test('chat sessions are private', async () => {
  const s = await as('pat1', `insert into public.chat_sessions (user_id, title) values ('${U.pat1}', 'Q') returning id`);
  await as('service', `insert into public.chat_messages (session_id, role, content) values ('${s.rows[0].id}', 'user', 'hi')`);
  assert.equal((await as('pat1', `select * from public.chat_messages`)).rows.length, 1);
  assert.equal((await as('doc1', `select * from public.chat_messages`)).rows.length, 0);
  await rejects(
    as('doc1', `insert into public.chat_sessions (user_id) values ('${U.pat1}')`),
    /row-level security/
  );
});
