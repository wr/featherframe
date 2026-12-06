import { test } from 'node:test';
import assert from 'node:assert/strict';
import { cleanTag, linkTag, visitAfterLoad, visitSource } from '../src/visit.ts';

const host = 'featherframe.app';

test('a link\'s tag is its ?ref=, else its utm_source, cleaned as the shop stores it', () => {
  assert.equal(linkTag(new URLSearchParams('utm_source=chatgpt.com')), 'chatgpt-com');
  assert.equal(linkTag(new URLSearchParams('ref=Reddit&utm_source=chatgpt.com')), 'reddit');
  assert.equal(linkTag(new URLSearchParams('code=SPRING')), null);
  assert.equal(linkTag(new URLSearchParams('ref=manual')), null);
  assert.equal(linkTag(new URLSearchParams('')), null);
  assert.equal(cleanTag('  --Hack a Day!!-- '), 'hack-a-day');
  assert.equal(cleanTag('x'.repeat(50)), 'x'.repeat(40));
});

test('a referring site is named as the shop names it', () => {
  assert.equal(visitSource(null, ''), 'direct');
  assert.equal(visitSource(null, 'www.google.com'), 'google');
  assert.equal(visitSource(null, 'google.co.uk'), 'google');
  assert.equal(visitSource(null, 'm.youtube.com'), 'youtube');
  assert.equal(visitSource(null, 'cloud.featherframe.app'), 'featherframe.app');
  assert.equal(visitSource(null, 'www.wells.ee'), 'wells.ee');
  assert.equal(visitSource(null, 'shop.wells.ee'), 'shop.wells.ee');
  assert.equal(visitSource(null, 'github.com'), 'github.com');
  assert.equal(visitSource('chatgpt.com', 'github.com'), 'chatgpt-com');
});

test('a tag or another site starts a visit, with its campaign', () => {
  assert.deepEqual(visitAfterLoad(null, { tag: 'chatgpt.com', campaign: 'Spring Launch', referrerHost: '', host }), { src: 'chatgpt-com', campaign: 'spring-launch' });
  assert.deepEqual(visitAfterLoad(null, { tag: null, referrerHost: 'www.google.com', host }), { src: 'google' });
  assert.deepEqual(visitAfterLoad({ src: 'google' }, { tag: null, referrerHost: 'github.com', host }), { src: 'github.com' });
  assert.deepEqual(visitAfterLoad({ src: 'google' }, { tag: 'reddit', referrerHost: '', host }), { src: 'reddit' });
  // a typed address in a fresh tab
  assert.deepEqual(visitAfterLoad(null, { tag: null, referrerHost: '', host }), { src: 'direct' });
});

test('a reload, back, a bare load or a page from this site keeps the tab\'s visit', () => {
  const prev = { src: 'chatgpt-com', campaign: 'x' };
  assert.equal(visitAfterLoad(prev, { tag: 'chatgpt.com', referrerHost: 'chatgpt.com', host, reload: true }), prev);
  assert.equal(visitAfterLoad(prev, { tag: null, referrerHost: '', host }), prev);
  assert.equal(visitAfterLoad(prev, { tag: null, referrerHost: host, host }), prev);
  // a page from this site with no visit yet (storage was blocked)
  assert.deepEqual(visitAfterLoad(null, { tag: null, referrerHost: host, host }), { src: 'direct' });
});
