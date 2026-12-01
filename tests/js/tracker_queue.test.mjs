import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const source = readFileSync(new URL('../../static/js/modules/tracker_queue.js', import.meta.url), 'utf8');
const { createTrackerQueue } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

function memoryStorage() {
  const values = new Map();
  return {
    values,
    getItem: key => values.get(key) ?? null,
    setItem: (key, value) => values.set(key, value),
    removeItem: key => values.delete(key),
  };
}

const reply = (body, status = 200) => ({ ok: status < 400, status, json: async () => body });

function setup(respond = () => reply({ success: true }), userId = 'asha', storage = memoryStorage()) {
  const requests = [];
  const queue = createTrackerQueue({
    userId,
    storage,
    locks: null,
    getCsrfToken: () => 'token',
    fetchImpl: async (url, options) => {
      requests.push({ url, body: JSON.parse(options.body), headers: options.headers });
      return respond(url, requests.length);
    },
  });
  return { queue, requests, storage };
}

test('synced changes are sent once and removed from storage', async () => {
  const { queue, requests, storage } = setup();
  queue.add('create', { company_name: 'Acme', role_title: 'SDE' });
  assert.equal(await queue.flush(), 1);
  assert.equal(await queue.flush(), 0);
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, '/api/applications');
  assert.equal(requests[0].body.queued_for, 'asha');
  assert.ok(requests[0].body.client_request_id);
  assert.equal(requests[0].headers['X-CSRFToken'], 'token');
  assert.equal(storage.values.size, 0);
});

test('two flushes started together do not send twice', async () => {
  const { queue, requests } = setup();
  queue.add('status', { status: 'Interview' }, 'app-1');
  await Promise.all([queue.flush(), queue.flush()]);
  assert.equal(requests.length, 1);
});

test('a network error keeps changes waiting with the same id', async () => {
  let offline = true;
  const { queue, requests } = setup(() => {
    if (offline) throw new TypeError('fetch failed');
    return reply({ success: true });
  });
  queue.add('create', { company_name: 'Acme', role_title: 'SDE' });
  await queue.flush();
  assert.equal(queue.items()[0].state, 'waiting');
  offline = false;
  await queue.flush();
  assert.equal(requests[1].body.client_request_id, requests[0].body.client_request_id);
  assert.equal(queue.items().length, 0);
});

test('a rejected change is marked failed and only resent on retry', async () => {
  let reject = true;
  const { queue, requests } = setup(() => (reject ? reply({ success: false, error: 'nope' }, 400) : reply({ success: true })));
  queue.add('update', { company_name: 'Acme' }, 'app-1');
  await queue.flush();
  assert.equal(queue.items()[0].state, 'failed');
  assert.equal(queue.items()[0].error, 'nope');
  await queue.flush();
  assert.equal(requests.length, 1);
  reject = false;
  await queue.flush({ retryFailed: true });
  assert.equal(queue.items().length, 0);
});

test('a login page response does not count as saved', async () => {
  const { queue } = setup(() => ({ ok: true, status: 200, json: async () => { throw new SyntaxError('html'); } }));
  queue.add('status', { status: 'Interview' }, 'app-1');
  await queue.flush();
  assert.equal(queue.items()[0].state, 'failed');
});

test('changes to one application merge into a single request', async () => {
  const { queue, requests } = setup();
  queue.add('update', { company_name: 'Acme', status: 'Applied' }, 'app-1');
  queue.add('status', { status: 'Interview' }, 'app-1');
  await queue.flush();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].url, '/api/applications/app-1');
  assert.deepEqual(requests[0].body, { company_name: 'Acme', status: 'Interview' });
});

test('queued changes can be edited and removed before syncing', async () => {
  const { queue, requests } = setup();
  const keep = queue.add('create', { company_name: 'Acme', role_title: 'SDE' });
  const drop = queue.add('create', { company_name: 'Globex', role_title: 'SDE' });
  queue.edit(keep, { role_title: 'Backend Intern' });
  queue.remove(drop);
  await queue.flush();
  assert.equal(requests.length, 1);
  assert.equal(requests[0].body.role_title, 'Backend Intern');
});

test('a replayed create applies later edits to the saved record', async () => {
  const { queue, requests } = setup((url) => reply({ success: true, duplicate: url === '/api/applications', app_id: 'app-9' }));
  queue.add('create', { company_name: 'Acme', role_title: 'SDE' });
  await queue.flush();
  assert.deepEqual(requests.map(request => request.url), ['/api/applications', '/api/applications/app-9']);
});

test('one student never sees or sends another student queue', async () => {
  const shared = memoryStorage();
  setup(undefined, 'asha', shared).queue.add('create', { company_name: 'Acme', role_title: 'SDE' });
  const other = setup(undefined, 'ravi', shared);
  assert.deepEqual(other.queue.items(), []);
  await other.queue.flush();
  assert.equal(other.requests.length, 0);
});
