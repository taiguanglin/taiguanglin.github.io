import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

// This repository has no package.json declaring the JavaScript module type.
// Load the browser module through a data URL so this test works with plain
// `node --test` without changing the site's module loading semantics.
const source = await readFile(new URL('../assets/review_status.js', import.meta.url), 'utf8');
const moduleUrl = `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const { areAllItemsConfirmed, recordReviewTimestamp } = await import(moduleUrl);

test('an empty list is not a confirmed lecture', () => {
    assert.equal(areAllItemsConfirmed([]), false);
    assert.equal(areAllItemsConfirmed(null), false);
});

test('played items are confirmed', () => {
    assert.equal(areAllItemsConfirmed([
        { meta: { lastPlayed: '2026-11-24 15:00' } },
        { meta: { lastPlayed: true } },
    ]), true);
});

test('zero-length items count as confirmed', () => {
    assert.equal(areAllItemsConfirmed([
        { meta: { lastPlayed: '2026-11-24 15:00' } },
        { zero: true },
    ]), true);
});

test('one unconfirmed item prevents lecture completion', () => {
    assert.equal(areAllItemsConfirmed([
        { meta: { lastPlayed: '2026-11-24 15:00' } },
        { meta: {} },
    ]), false);
});

test('editing alone does not confirm an unplayed item', () => {
    const item = {};
    recordReviewTimestamp(item, 'lastEdited', '2026-12-08 16:20');
    assert.equal(item.meta.lastEdited, '2026-12-08 16:20');
    assert.equal(areAllItemsConfirmed([item]), false);
});

test('play and edit timestamp changes both preserve the completion check', () => {
    const items = [
        { meta: { lastPlayed: '2026-12-08 16:00' } },
        { meta: { lastPlayed: '2026-12-08 16:01' } },
    ];
    recordReviewTimestamp(items[0], 'lastEdited', '2026-12-08 16:20');
    assert.equal(areAllItemsConfirmed(items), true);
    recordReviewTimestamp(items[1], 'lastPlayed', '2026-12-08 16:21');
    assert.equal(areAllItemsConfirmed(items), true);
    assert.equal(items[0].meta.lastEdited, '2026-12-08 16:20');
    assert.equal(items[1].meta.lastPlayed, '2026-12-08 16:21');
});
