import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const source = readFileSync(new URL('../../static/js/modules/analysis_tab_lock.js', import.meta.url), 'utf8');
const { createTabLock } = await import(`data:text/javascript,${encodeURIComponent(source)}`);

function setup(t) {
  t.mock.timers.enable({ apis: ['setInterval', 'Date'] });
  const open = [];
  const silent = new Set();
  class Channel {
    constructor(name) { this.name = name; open.push(this); }
    postMessage(data) {
      if (silent.has(data.tabId)) return;
      for (const peer of open) {
        if (peer !== this && peer.name === this.name) peer.onmessage?.({ data });
      }
    }
    close() { open.splice(open.indexOf(this), 1); }
  }
  const tabs = [];
  t.after(() => tabs.forEach(tab => tab.close()));
  return {
    silent,
    Channel,
    tab(options = {}) {
      const created = createTabLock({ scope: 'student-1', Channel, ...options });
      tabs.push(created);
      return created;
    },
  };
}

test('a second tab is blocked while the first runs and freed when it finishes', t => {
  const browser = setup(t);
  const states = [];
  const first = browser.tab();
  const second = browser.tab({ onChange: state => states.push(state.blocked) });
  first.start();
  assert.equal(second.isBlocked(), true);
  first.release();
  assert.equal(second.isBlocked(), false);
  assert.deepEqual(states, [true, false]);
});

test('a tab opened mid-run learns about the analysis immediately', t => {
  const browser = setup(t);
  browser.tab().start();
  assert.equal(browser.tab().isBlocked(), true);
});

test('heartbeats keep a live tab blocking past the expiry window', t => {
  const browser = setup(t);
  const first = browser.tab();
  const second = browser.tab();
  first.start();
  for (let i = 0; i < 15; i += 1) t.mock.timers.tick(1000);
  assert.equal(second.isBlocked(), true);
});

test('a tab that goes silent without saying goodbye expires', t => {
  const browser = setup(t);
  let heard;
  class Spy extends browser.Channel {
    postMessage(data) { heard = data.tabId; super.postMessage(data); }
  }
  const first = browser.tab({ Channel: Spy });
  const second = browser.tab();
  first.start();
  assert.equal(second.isBlocked(), true);
  browser.silent.add(heard);
  for (let i = 0; i < 9; i += 1) t.mock.timers.tick(1000);
  assert.equal(second.isBlocked(), false);
});

test('different users do not affect each other', t => {
  const browser = setup(t);
  browser.tab({ scope: 'student-1' }).start();
  assert.equal(browser.tab({ scope: 'student-2' }).isBlocked(), false);
});

test('continuing anyway unblocks for the known run only', t => {
  const browser = setup(t);
  const first = browser.tab();
  const second = browser.tab();
  first.start();
  second.continueAnyway();
  assert.equal(second.isBlocked(), false);
  browser.tab().start();
  assert.equal(second.isBlocked(), true);
});

test('a cancel request reaches only a cancellable run', t => {
  const browser = setup(t);
  let cancelled = 0;
  const first = browser.tab({ onCancelRequest: () => { cancelled += 1; } });
  const second = browser.tab();
  first.start();
  second.cancelOthers();
  assert.equal(cancelled, 0);
  first.setCancellable();
  second.cancelOthers();
  assert.equal(cancelled, 1);
});

test('without BroadcastChannel nothing is blocked', () => {
  const tab = createTabLock({ Channel: null });
  tab.start();
  assert.equal(tab.isBlocked(), false);
  tab.close();
});
