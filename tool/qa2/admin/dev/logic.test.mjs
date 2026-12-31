// 不需要瀏覽器的測試：node --test tool/qa2/admin/dev/logic.test.mjs
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { diff } from '../js/diff.js';
import { Drafts } from '../js/drafts.js';
import { GitHub, blobSha, redact } from '../js/github.js';
import * as manage from '../js/manage.js';
import * as model from '../js/model.js';
import { unpublished } from '../js/publish.js';
import { Cancelled } from '../js/save.js';
import { Store } from '../js/store.js';
import { applyOverrides, makeOverride } from '../js/trad.js';
import { SESSIONS, TAGS, TOC, edited, fixture, pathOf, schemas, segmentId, write } from './fixture.mjs';
import { MockGitHub } from './mock_github.mjs';
import { readData } from './serve.mjs';

const TOKEN = 'github_pat_TESTTESTTEST';
const never = () => { throw new Error('不該詢問'); };

class MemoryDb {
    data = { drafts: new Map(), archive: new Map(), files: new Map(), summaries: new Map(), meta: new Map() };
    broken = false;
    keys = { drafts: 'key', archive: 'at', files: 'path', summaries: 'path', meta: 'key' };
    async get(store, key) { return structuredClone(this.data[store].get(key)); }
    async all(store) { return structuredClone([...this.data[store].values()]); }
    async write(store, puts, deletes = []) {
        if (this.broken) throw new DOMException('full', 'QuotaExceededError');
        puts.forEach((r) => this.data[store].set(r[this.keys[store]], structuredClone(r)));
        deletes.forEach((k) => this.data[store].delete(k));
    }
    async clear(stores) { stores.forEach((s) => this.data[s].clear()); }
}

class MemoryLocal {
    data = new Map();
    full = false;
    get length() { return this.data.size; }
    key(i) { return [...this.data.keys()][i]; }
    getItem(k) { return this.data.get(k) ?? null; }
    setItem(k, v) {
        if (this.full) throw new DOMException('full', 'QuotaExceededError');
        this.data.set(k, v);
    }
    removeItem(k) { this.data.delete(k); }
}

async function world({ files = fixture(), db = new MemoryDb(), local = new MemoryLocal(), mock = new MockGitHub(files, { token: TOKEN }), site = null } = {}) {
    const states = [];
    const problems = [];
    let store;
    const github = new GitHub({
        api: 'https://api.test', owner: 'o', repo: 'r', branch: 'main', getToken: () => TOKEN,
        fetch: async (url, init) => {
            const headers = Object.fromEntries(Object.entries(init.headers).map(([k, v]) => [k.toLowerCase(), v]));
            const r = mock.handle({ method: init.method, path: url.slice('https://api.test'.length), headers, body: init.body });
            if (r.drop) throw new TypeError('network ' + init.headers.Authorization);
            return new Response(JSON.stringify(r.body), { status: r.status, headers: r.headers });
        },
    });
    const drafts = new Drafts({ db, local, freeSpace: () => store.freeSpace(), onState: (s) => states.push(s) });
    store = new Store({ github, db, drafts, schemas, dumps: write, fetchSite: async (p) => (site ? site.get(p) ?? null : mock.read(p, mock.first) ?? null) });
    store.on('problem', (e) => problems.push(e));
    await drafts.load();
    await store.start();
    await store.index();
    return { store, drafts, github, mock, db, local, states, problems };
}

async function type(store, id, text) {
    await store.open(id);
    return store.edit(id, (seg, base) => model.setBook(seg, base, 'a', text), 'a');
}
const segs = (text) => new Map(JSON.parse(text).segments.map((s) => [s.id, s]));

test('20 段修改只有一次提交，差異只含那 20 段', async () => {
    const { store, mock } = await world();
    const ids = [1, 2, 3, 4, 5, 6, 7, 13, 14, 15, 16, 18, 19, 25, 26, 27, 28, 29, 30, 36].map(segmentId);
    for (const id of ids) await type(store, id, '改过的回答 ' + id);
    const { files } = await store.save(never);
    assert.equal(mock.history().length, 2);
    assert.equal(files.size, 3);
    assert.deepEqual(mock.changed(mock.head), SESSIONS.map(pathOf));
    const changed = SESSIONS.flatMap((s) => {
        const [a, b] = [segs(mock.read(pathOf(s), mock.first)), segs(mock.read(pathOf(s)))];
        assert.deepEqual([...a.keys()], [...b.keys()]);
        return [...b.keys()].filter((id) => !model.same(a.get(id), b.get(id)));
    });
    assert.deepEqual(changed, ids);
    assert.equal(store.drafts.size, 0);
    assert.match(mock.commits.get(mock.head).message, /校對 20 段/);
});

test('正式資料：跨場改 20 段，每檔只有那幾段的文字行不同', async () => {
    const { store, mock } = await world({ files: readData() });
    const ids = [...store.rows.keys()].filter((_, i) => i % 460 === 7).slice(0, 20);
    assert.equal(ids.length, 20);
    for (const id of ids) {
        await store.open(id);
        store.edit(id, (seg) => { seg.asker.anonymous = !seg.asker.anonymous; });
    }
    await store.save(never);
    let lines = 0;
    for (const path of mock.changed(mock.head)) {
        const [a, b] = [mock.read(path, mock.first).split('\n'), mock.read(path).split('\n')];
        assert.equal(a.length, b.length);
        lines += a.filter((l, i) => l !== b[i]).length;
    }
    assert.equal(lines, 20);
    assert.equal(mock.history().length, 2);
});

test('改回原樣就不算修改', async () => {
    const { store } = await world();
    for (const n of [1, 30]) {
        const id = segmentId(n);
        const { seg } = await store.open(id);
        await type(store, id, '改');
        assert.equal(store.drafts.size, 1);
        await type(store, id, seg.book.a);
        assert.equal(store.drafts.size, 0);
    }
});

test('儲存途中有別的提交改了不同段：自動合併，兩邊都在', async () => {
    const { store, mock } = await world();
    await type(store, segmentId(1), '我的');
    const path = pathOf(SESSIONS[0]);
    mock.faults.push({
        method: 'PATCH', match: '/refs/',
        before: () => mock.push({ [path]: edited(mock.read(path), segmentId(2), (s) => { s.book.a = '别人的'; }) }),
    });
    await store.save(never);
    const now = segs(mock.read(path));
    assert.equal(now.get(segmentId(1)).book.a, '我的');
    assert.equal(now.get(segmentId(2)).book.a, '别人的');
    assert.equal(mock.history().length, 3);
    assert.ok(mock.log.filter((r) => r.method === 'PATCH').every((r) => JSON.parse(r.body).force === false));
});

for (const [answer, expected, left] of [['mine', '我的', 0], ['theirs', '别人的', 0], ['later', '别人的', 1]]) {
    test(`同一段都改過會詢問：${answer}`, async () => {
        const { store, mock, db } = await world();
        const id = segmentId(1);
        const path = pathOf(SESSIONS[0]);
        await type(store, id, '我的');
        await type(store, segmentId(3), '另一段');
        mock.push({ [path]: edited(mock.read(path), id, (s) => { s.book.a = '别人的'; }) });
        let asked = 0;
        const result = await store.save(async (list) => {
            asked += list.length;
            assert.equal(list[0].theirs.book.a, '别人的');
            assert.equal(list[0].combined, null);
            return [answer];
        });
        assert.equal(asked, 1);
        assert.equal(segs(mock.read(path)).get(id).book.a, expected);
        assert.equal(segs(mock.read(path)).get(segmentId(3)).book.a, '另一段');
        assert.equal(store.drafts.size, left);
        // 捨棄的一方仍留在這台裝置。
        assert.equal((await db.all('archive')).length, answer === 'theirs' ? 1 : 0);
        assert.equal(result.later.length, left);
    });
}

test('同一段改了不同欄位：可以兩邊都保留', async () => {
    const { store, mock } = await world();
    const id = segmentId(1);
    const path = pathOf(SESSIONS[0]);
    await type(store, id, '我的');
    mock.push({ [path]: edited(mock.read(path), id, (s) => { s.flags = ['privacy']; }) });
    await store.save(async () => ['both']);
    const seg = segs(mock.read(path)).get(id);
    assert.equal(seg.book.a, '我的');
    assert.deepEqual(seg.flags, ['privacy']);
});

test('取消衝突對話框：不提交，修改仍在', async () => {
    const { store, mock } = await world();
    const path = pathOf(SESSIONS[0]);
    await type(store, segmentId(1), '我的');
    mock.push({ [path]: edited(mock.read(path), segmentId(1), (s) => { s.book.a = '别人的'; }) });
    const head = mock.head;
    await assert.rejects(store.save(async () => null), Cancelled);
    assert.equal(mock.head, head);
    assert.equal(store.view(segmentId(1)).seg.book.a, '我的');
});

test('儲存途中又修改：先存的進提交，後改的留作草稿', async () => {
    const { store, mock } = await world();
    const id = segmentId(1);
    await type(store, id, '第一版');
    mock.faults.push({ method: 'POST', match: '/git/commits', before: () => store.edit(id, (s, b) => model.setBook(s, b, 'a', '第二版')) });
    await store.save(never);
    assert.equal(segs(mock.read(pathOf(SESSIONS[0]))).get(id).book.a, '第一版');
    assert.equal(store.view(id).seg.book.a, '第二版');
    await store.save(never);
    assert.equal(segs(mock.read(pathOf(SESSIONS[0]))).get(id).book.a, '第二版');
});

test('更新 ref 後斷線：認得其實已經成功，不重複提交', async () => {
    const { store, mock } = await world();
    await type(store, segmentId(1), '我的');
    mock.faults.push({ method: 'PATCH', match: '/refs/', drop: true });
    await store.save(never);
    assert.equal(store.drafts.size, 0);
    assert.equal(mock.history().length, 2);
});

for (const [name, fault, kind] of [
    ['401', { status: 401 }, 'auth'], ['403 權限不足', { status: 403, body: { message: 'Resource not accessible by personal access token' } }, 'forbidden'],
    ['429', { status: 429, headers: { 'retry-after': '60' } }, 'rate'], ['403 次數用完', { status: 403, headers: { 'x-ratelimit-remaining': '0' } }, 'rate'],
    ['500', { status: 500 }, 'server'], ['斷線', { drop: true, status: 500 }, 'network'],
    ['訊息帶出權杖', { status: 422, body: { message: 'bad ' + TOKEN } }, null],
]) {
    test(`存檔失敗不遺失、不洩漏權杖：${name}`, async () => {
        const { store, mock, db } = await world();
        await type(store, segmentId(1), '我的');
        mock.faults.push({ method: 'POST', match: '/git/trees', ...fault });
        await assert.rejects(store.save(never), (error) => {
            if (kind) assert.equal(error.kind, kind);
            assert.ok(!`${error.message}${error.stack}${JSON.stringify(error)}`.includes(TOKEN));
            return true;
        });
        assert.equal((await db.all('drafts')).length, 1);
        assert.equal(mock.history().length, 1);
        await store.save(never);
        assert.equal(store.drafts.size, 0);
    });
}

test('409 與 422 衝突會重讀後再試', async () => {
    for (const status of [409, 422]) {
        const { store, mock } = await world();
        await type(store, segmentId(1), '我的');
        mock.faults.push({ method: 'PATCH', match: '/refs/', status, body: { message: 'Update is not a fast forward' } });
        await store.save(never);
        assert.equal(segs(mock.read(pathOf(SESSIONS[0]))).get(segmentId(1)).book.a, '我的');
    }
});

test('權杖不進網址與提交內容', async () => {
    const { store, mock } = await world();
    await type(store, segmentId(1), '我的');
    await store.save(never);
    for (const r of mock.log) assert.ok(!`${r.path}${r.body || ''}`.includes(TOKEN));
    await type(store, segmentId(1), '不小心貼上 ' + TOKEN);
    await assert.rejects(store.save(never), { kind: 'invalid' });
    assert.ok(!redact('x ghp_abcdef123 y').includes('ghp_'));
});

test('只有不合規則的那一段不存，其餘照存', async () => {
    const { store, mock } = await world();
    await type(store, segmentId(1), '好的');
    await store.open(segmentId(2));
    store.edit(segmentId(2), (s) => { s.audio.parts[0].end = 999; });
    const { problems } = await store.save(never);
    assert.deepEqual(problems.map((p) => p.draft.id), [segmentId(2)]);
    assert.equal(segs(mock.read(pathOf(SESSIONS[0]))).get(segmentId(1)).book.a, '好的');
    assert.equal(store.drafts.size, 1);
});

test('讀取 main 的最新內容，不是部署版本；離線時用上次的', async () => {
    const files = fixture();
    const mock = new MockGitHub(files, { token: TOKEN });
    const path = pathOf(SESSIONS[0]);
    mock.push({ [path]: edited(mock.read(path), segmentId(1), (s) => { s.book.a = '較新'; }) });
    const db = new MemoryDb();
    const { store } = await world({ mock, db, site: files });
    assert.equal((await store.open(segmentId(1))).seg.book.a, '較新');
    assert.equal(mock.log.filter((r) => r.path.includes('/git/blobs/')).length, 1, '沒變的檔案不耗用 API');
    mock.faults.push({ method: 'GET', match: '/git/ref/', drop: true, status: 500 });
    const again = await world({ mock, db, site: files });
    assert.equal(again.store.offline, true);
    assert.equal((await again.store.open(segmentId(1))).seg.book.a, '較新');
});

// ---- 草稿 ----

test('沒有任何 await 就關閉分頁，重開仍在', async () => {
    const db = new MemoryDb();
    const local = new MemoryLocal();
    const { store } = await world({ db, local });
    await store.open(segmentId(1));
    store.edit(segmentId(1), (s, b) => model.setBook(s, b, 'a', '最後一個字'));
    assert.equal(db.data.drafts.size, 0);       // 還沒寫進 IndexedDB
    const again = await world({ db, local });
    assert.equal((await again.store.open(segmentId(1))).seg.book.a, '最後一個字');
    assert.equal(local.data.size, 0);
    assert.equal(db.data.drafts.size, 1);
});

test('額度用完：大聲說、不擋編輯與存檔、不遺失', async () => {
    const { store, drafts, db, local, states, mock } = await world();
    db.broken = true;
    await type(store, segmentId(1), '第一段');
    await drafts.flush();
    assert.equal(drafts.state, 'backup');
    local.full = true;
    await type(store, segmentId(2), '第二段');
    await drafts.flush();
    assert.equal(drafts.state, 'failed');
    assert.deepEqual([...new Set(states)], ['backup', 'failed']);
    assert.equal(store.view(segmentId(2)).seg.book.a, '第二段');
    await store.save(never);
    const now = segs(mock.read(pathOf(SESSIONS[0])));
    assert.deepEqual([now.get(segmentId(1)).book.a, now.get(segmentId(2)).book.a], ['第一段', '第二段']);
});

test('快取佔滿時先讓出快取，草稿照樣寫入', async () => {
    const { store, drafts, db } = await world();
    const { write: real } = db;
    db.write = async function limited(name, ...rest) {
        if (this.data.files.size) throw new DOMException('full', 'QuotaExceededError');
        return real.call(this, name, ...rest);
    };
    await type(store, segmentId(1), '我的');
    await drafts.flush();
    assert.equal(drafts.state, 'ok');
    assert.equal(db.data.drafts.size, 1);
});

test('提交成功但來不及清草稿：下次開啟自動清掉', async () => {
    const { store, mock, db, local } = await world();
    await type(store, segmentId(1), '我的');
    await store.drafts.flush();
    const left = structuredClone(db.data.drafts);
    await store.save(never);
    db.data.drafts = left;
    const again = await world({ mock, db, local });
    await new Promise((r) => setTimeout(r, 20));
    assert.equal(again.store.drafts.size, 0);
});

test('遠端更新或整批修改時，正在打字的段落不會失效', async () => {
    const { store, mock } = await world({ files: readData() });
    const id = [...store.rows.keys()][0];
    await store.open(id);
    store.pin(id);
    await store.editMany([...store.rows.values()].filter((r) => r.at === 0).map((r) => r.id).slice(1, 60), (s) => { s.flags = ['unclear']; });
    assert.equal(store.edit(id, (s) => { s.flags = ['privacy']; }), '');
    const { path } = store.rows.get(id);
    mock.push({ [path]: edited(mock.read(path), id, (s) => { s.asker.anonymous = true; }) });
    const refreshing = store.refresh();
    for (let i = 0; i < 50; i++) {
        assert.equal(store.edit(id, (s) => { s.verbatim.q += '字'; }), '');
        await new Promise((r) => setTimeout(r));
    }
    await refreshing;
    assert.ok(store.view(id).seg.verbatim.q.endsWith('字'.repeat(50)));
});

// ---- 規則 ----

test('通過、無書稿、空白提問', () => {
    const seg = JSON.parse(fixture().get(pathOf(SESSIONS[2]))).segments[0];
    const base = model.clone(seg);
    assert.match(model.approveBlock(seg).stop, /還沒有書稿/);
    model.startFromVerbatim(seg, base);
    assert.equal(seg.book.status, 'ai');
    assert.equal(seg.book.checks.passed, false);
    model.approve(seg, { now: '2025-01-01 00:00' });
    assert.deepEqual([seg.book.status, seg.book.origin, seg.book.checks], ['reviewed', 'manual', null]);
    model.setBook(seg, base, 'q', '');
    assert.ok(model.approveBlock(seg).ask);
    assert.equal(seg.book.status, 'reviewed');
});

test('改起點不動其他段；造成重疊會列出', async () => {
    const { store } = await world();
    const before = model.clone((await store.open(segmentId(2))).session);
    store.edit(segmentId(2), (s) => model.setEdge(s, 0, 'start', 4.5, 60));
    const view = store.view(segmentId(2));
    assert.deepEqual(model.overlaps(view.seg, view.now).map((o) => [o.id, o.seconds, o.before]), [[segmentId(1), 0.5, true]]);
    assert.deepEqual(view.now.segments.filter((s) => s.id !== segmentId(2)), before.segments.filter((s) => s.id !== segmentId(2)));
    assert.equal(store.drafts.size, 1);
    assert.match(store.edit(segmentId(2), (s) => model.setEdge(s, 0, 'start', 99, 60)), /早於/);
});

test('建議結尾：接受、維持、還原', async () => {
    const { store } = await world();
    const id = segmentId(3);
    await store.open(id);
    assert.equal(store.rows.get(id).tail, true);
    store.edit(id, (s) => model.acceptTail(s));
    let { seg } = store.view(id);
    assert.equal(seg.audio.parts[0].end, 11.5);
    assert.ok(seg.audio.tail.checked_at);
    assert.equal(store.rows.get(id).tail, false);
    store.edit(id, (s) => model.restoreTail(s));
    ({ seg } = store.view(id));
    assert.equal(seg.audio.parts[0].end, 13);
    store.undo();
    store.undo();
    assert.equal(store.drafts.size, 0);
});

test('佇列、排序、進度', async () => {
    const { store } = await world();
    const queue = (name, sort = 'date', part = '') => model.buildQueue(store.rows.values(), { queue: name, sort, part }, store.toc);
    assert.deepEqual(queue('failed'), [segmentId(13)]);
    assert.deepEqual(queue('privacy'), [segmentId(14)]);
    assert.deepEqual(queue('exclude'), [segmentId(15)]);
    assert.deepEqual(queue('tail'), [segmentId(3)]);
    assert.equal(queue('todo').length, 35);
    assert.deepEqual(queue('all', 'toc').slice(0, 3), [4, 5, 6].map(segmentId));
    assert.equal(queue('all', 'recent')[0], segmentId(25));
    assert.equal(queue('all', 'date', 't-xiaoye').length, 3);
    assert.equal(queue('all', 'date', 'none').length, 33);
    const parts = model.progress(store.rows.values(), store.toc);
    assert.deepEqual(parts.map((p) => p.total), [36, 0, 0, 3, 0, 0, 33]);
    assert.equal(parts[0].done, 1);
});

test('排序只改必要的段落', () => {
    const list = [1, 2, 3, 4, 5].map((n) => ({ id: 's' + n, order: n * 10 }));
    assert.deepEqual([...model.reorder(list, ['s4'], 's2')], [['s4', 11]]);
    assert.deepEqual([...model.reorder(list, ['s1'], null)], [['s1', 51]]);
    const tight = [1, 2, 3].map((n) => ({ id: 's' + n, order: n }));
    assert.deepEqual([...model.reorder(tight, ['s3'], 's1')], [['s3', 1], ['s1', 2], ['s2', 3]]);
    assert.deepEqual([...model.reorder([{ id: 'a', order: null }, { id: 'b', order: null }], ['b'], 'a')], [['b', 1], ['a', 2]]);
});

// ---- 目錄與標籤 ----

test('標籤：沒有 tags.json 時新增並建立；合併、改名、刪除', async () => {
    const { store, mock } = await world();
    assert.equal(mock.read(TAGS), undefined);
    const [a, b] = [manage.addTag(store, '双盘', '修行方法'), manage.addTag(store, '跏趺坐', '修行方法')];
    assert.match(a.id, /^tag-[0-9a-z-]+$/);
    for (const [n, t] of [[1, a], [2, b], [3, b]]) {
        await store.open(segmentId(n));
        store.edit(segmentId(n), (s) => model.toggleTag(s, t.id));
    }
    await store.save(never);
    assert.equal(mock.history().length, 2);
    assert.equal(JSON.parse(mock.read(TAGS)).tags.length, 2);

    // 改名只動標籤表，不改寫段落。
    assert.equal(manage.editTag(store, a.id, { name: '雙盤坐', group: '修行方法', definition: '', synonyms: [] }), '');
    await store.save(never);
    assert.deepEqual(mock.changed(mock.head), [TAGS]);
    assert.match(manage.editTag(store, a.id, { name: '跏趺坐' }), /同名/);

    assert.equal(await manage.mergeTags(store, b.id, a.id), '');
    await store.save(never);
    const tags = JSON.parse(mock.read(TAGS)).tags;
    assert.deepEqual(tags.map((t) => [t.id, t.synonyms]), [[a.id, ['跏趺坐']]]);
    assert.deepEqual(segs(mock.read(pathOf(SESSIONS[0]))).get(segmentId(2)).tags, [a.id]);

    assert.equal(await manage.removeTag(store, a.id), '');
    await store.save(never);
    assert.deepEqual(JSON.parse(mock.read(TAGS)).tags, []);
    assert.deepEqual(segs(mock.read(pathOf(SESSIONS[0]))).get(segmentId(1)).tags, []);
});

const nodesOf = (text) => new Map(JSON.parse(text).nodes.map((n) => [n.id, n]));
const titles = (store, parent) => store.toc.children(parent).map((n) => n.title);

test('目錄：有段落不可直接刪、合併會搬移、復原', async () => {
    const { store, mock } = await world();
    assert.match(manage.removeNode(store, 't-xiaoye-01'), /還有 2 段/);
    assert.match(manage.reparentNode(store, 't-xiaoye-01', 't-xiaoye-01'), /自己/);
    const id = manage.addNode(store, 't-xiaoye-01', '新節點');
    assert.match(manage.removeNode(store, 't-xiaoye-01'), /子節點/);
    assert.equal(manage.moveNode(store, 't-xiaoye-02', -1), '');
    assert.deepEqual(store.toc.children('t-xiaoye').map((n) => n.id), ['t-xiaoye-02', 't-xiaoye-01']);
    assert.equal(await manage.mergeNodes(store, 't-xiaoye-01', 't-xiaoye-02'), '');
    assert.deepEqual(store.inNode('t-xiaoye-02').map((r) => r.id), [6, 4, 5].map(segmentId));
    assert.equal(store.toc.byId.get(id).parent, 't-xiaoye-02');
    store.undo();
    assert.deepEqual(store.inNode('t-xiaoye-01').map((r) => r.id), [4, 5].map(segmentId));
    await manage.mergeNodes(store, 't-xiaoye-01', 't-xiaoye-02');
    await store.save(never);
    assert.equal(mock.history().length, 2);
    assert.ok(!mock.read(TOC).includes('"t-xiaoye-01"'));
});

test('最上層：新增、插入、改名、排序；代號不變，篇別與進度跟著變', async () => {
    const { store, mock } = await world();
    const before = nodesOf(mock.read(TOC));
    const last = manage.addNode(store, null, '附錄');
    const first = manage.addNode(store, null, '导读', 't-yili');
    const middle = manage.addNode(store, null, '中間', 't-xiaoye');
    assert.deepEqual(titles(store, null), ['导读', '义理', '修心', '中間', '消业', '生活', '其他', '附錄']);
    assert.equal(manage.renameNode(store, 't-yili', '義理篇'), '');
    assert.equal(manage.moveNode(store, 't-yili', -1), '');
    assert.match(manage.moveNode(store, 't-yili', -1), /第一個/);
    assert.equal(manage.moveNode(store, last, -1), '');
    assert.deepEqual(titles(store, null), ['義理篇', '导读', '修心', '中間', '消业', '生活', '附錄', '其他']);
    assert.deepEqual(model.progress(store.rows.values(), store.toc).map((p) => p.title), ['全部', ...titles(store, null), '未歸類']);
    await store.save(never);
    const after = nodesOf(mock.read(TOC));
    assert.equal(mock.history().length, 2);
    assert.deepEqual(mock.changed(mock.head), [TOC]);
    assert.deepEqual([...after.keys()].sort(), [...before.keys(), first, middle, last].sort());
    assert.equal(after.get('t-yili').title, '義理篇');
    assert.deepEqual(model.checkToc([...after.values()]), []);
    for (const n of [first, middle, last]) assert.match(n, /^t-[0-9a-f]{10}$/);
});

test('一般節點升為最上層、最上層移到別的節點底下；段落不必改寫', async () => {
    const { store, mock } = await world();
    assert.equal(manage.reparentNode(store, 't-xiaoye-01', null), '');
    assert.equal(store.toc.root('t-xiaoye-01'), 't-xiaoye-01');
    assert.deepEqual(model.buildQueue(store.rows.values(), { queue: 'all', sort: 'toc', part: 't-xiaoye-01' }, store.toc), [4, 5].map(segmentId));
    assert.match(manage.reparentNode(store, 't-xiaoye', 't-xiaoye-02'), /自己/);
    assert.equal(manage.reparentNode(store, 't-xiaoye', 't-xiuxin-01'), '');
    assert.equal(store.toc.path('t-xiaoye-02'), '修心 › 双盘 › 消业 › 冤亲债主');
    await store.save(never);
    assert.deepEqual(mock.changed(mock.head), [TOC]);
    const now = nodesOf(mock.read(TOC));
    assert.deepEqual([now.get('t-xiaoye-01').parent, now.get('t-xiaoye').parent], [null, 't-xiuxin-01']);
    assert.equal(now.size, 8);
});

test('刪除有內容的最上層：段落與子節點搬走後才刪，可復原，存檔內容正確', async () => {
    const { store, mock } = await world();
    await store.open(segmentId(7));
    store.edit(segmentId(7), (s) => model.place(s, 't-xiaoye', 1));
    await store.save(never);
    assert.match(manage.removeNode(store, 't-xiaoye'), /子節點/);
    assert.match(await manage.mergeNodes(store, 't-xiaoye', 't-xiaoye-02'), /自己/);
    assert.equal(await manage.mergeNodes(store, 't-xiaoye', 't-xiuxin'), '');
    assert.equal(store.toc.byId.has('t-xiaoye'), false);
    assert.deepEqual(titles(store, 't-xiuxin'), ['双盘', '疾病', '冤亲债主']);
    assert.deepEqual(store.inNode('t-xiuxin').map((r) => r.id), [segmentId(7)]);

    store.undo();
    assert.equal(store.drafts.size, 0);
    assert.equal(store.rows.get(segmentId(7)).toc, 't-xiaoye');
    assert.deepEqual(titles(store, 't-xiaoye'), ['疾病', '冤亲债主']);

    await manage.mergeNodes(store, 't-xiaoye', 't-xiuxin');
    await store.save(never);
    assert.deepEqual(mock.changed(mock.head), [pathOf(SESSIONS[0]), TOC]);
    const now = nodesOf(mock.read(TOC));
    assert.equal(now.has('t-xiaoye'), false);
    assert.deepEqual(['t-xiaoye-01', 't-xiaoye-02'].map((id) => now.get(id).parent), ['t-xiuxin', 't-xiuxin']);
    const seg = segs(mock.read(pathOf(SESSIONS[0])));
    assert.equal(seg.get(segmentId(7)).toc.new, 't-xiuxin');
    assert.equal(seg.get(segmentId(4)).toc.new, 't-xiaoye-01');
});

test('空的最上層可直接刪、可復原；最後一個不能刪', async () => {
    const { store, mock } = await world();
    for (const id of ['t-yili', 't-shenghuo', 't-qita']) assert.equal(manage.removeNode(store, id), '');
    store.undo();
    assert.deepEqual(titles(store, null), ['修心', '消业', '其他']);
    assert.equal(manage.removeNode(store, 't-qita'), '');
    assert.equal(await manage.mergeNodes(store, 't-xiaoye', 't-xiuxin'), '');
    assert.equal(manage.isLastRoot(store, 't-xiuxin'), true);
    await manage.placeMany(store, [4, 5, 6].map(segmentId), null);
    for (const id of ['t-xiaoye-01', 't-xiaoye-02', 't-xiuxin-01']) assert.equal(manage.removeNode(store, id), '');
    assert.equal(manage.removeNode(store, 't-xiuxin'), manage.LAST_ROOT);
    await store.save(never);
    assert.deepEqual([...nodesOf(mock.read(TOC)).keys()], ['t-xiuxin']);
    assert.deepEqual(segs(mock.read(pathOf(SESSIONS[0]))).get(segmentId(4)).toc.new_order, null);
});

const changeToc = (mock, fn) => {
    const doc = JSON.parse(mock.read(TOC));
    fn(doc.nodes, new Map(doc.nodes.map((n) => [n.id, n])), doc);
    mock.push({ [TOC]: write('toc', doc) });
};
// 存檔被擋下後，重新讀取、照提示修好，就能再存。
async function recover(store, message, fixes) {
    const { head } = store;
    await assert.rejects(store.save(never), message);
    assert.equal(store.head, head);
    await store.refresh();
    await store.index();
    const found = [];
    for (let t = manage.troubles(store); t.length; t = manage.troubles(store)) {
        found.push(t[0].fix);
        if (t[0].ids) await manage.placeMany(store, t[0].ids, 't-qita');
        else t[0].run();
    }
    assert.deepEqual(found, fixes);
    await store.save(never);
}

test('兩人同時改目錄：改不同節點自動合併，同層新增不撞順序', async () => {
    const { store, mock } = await world();
    const mine = manage.addNode(store, null, '我的篇');
    manage.renameNode(store, 't-yili', '義理');
    changeToc(mock, (nodes, by) => {
        by.get('t-xiuxin').title = '修心篇';
        nodes.push({ id: 't-other', title: '別人的篇', parent: null, order: 6 });
    });
    await store.save(never);
    const now = nodesOf(mock.read(TOC));
    assert.deepEqual([now.get('t-yili').title, now.get('t-xiuxin').title], ['義理', '修心篇']);
    assert.notEqual(now.get(mine).order, now.get('t-other').order);
    assert.deepEqual(model.checkToc([...now.values()]), []);
});

test('同時各刪一個最上層，不會變成沒有最上層', async () => {
    const { store, mock } = await world();
    changeToc(mock, (nodes, by, doc) => { doc.nodes = [by.get('t-yili'), by.get('t-qita')]; });
    for (const id of [4, 5, 6]) mock.push({ [pathOf(SESSIONS[0])]: edited(mock.read(pathOf(SESSIONS[0])), segmentId(id), (s) => { s.toc.new = s.toc.new_order = null; }) });
    await store.refresh();
    await store.index();
    assert.equal(manage.removeNode(store, 't-yili'), '');
    changeToc(mock, (nodes, by, doc) => { doc.nodes = [by.get('t-yili')]; });
    await assert.rejects(store.save(never), /至少要保留一個最上層/);
    assert.deepEqual([...nodesOf(mock.read(TOC)).keys()], ['t-yili']);
});

test('刪除最上層時，別處在底下新增子節點：擋下，放回後可存', async () => {
    const { store, mock } = await world();
    manage.removeNode(store, 't-yili');
    changeToc(mock, (nodes) => nodes.push({ id: 't-child', title: '新來的', parent: 't-yili', order: 1 }));
    manage.renameNode(store, 't-qita', '雜項');
    await recover(store, /上層不存在/, ['放回這個節點']);
    const now = nodesOf(mock.read(TOC));
    assert.deepEqual([now.get('t-yili').parent, now.get('t-child').parent, now.get('t-qita').title], [null, 't-yili', '雜項']);
});

test('互相移到對方底下：擋下，移到最上層後可存', async () => {
    const { store, mock } = await world();
    manage.reparentNode(store, 't-yili', 't-qita');
    changeToc(mock, (nodes, by) => { Object.assign(by.get('t-qita'), { parent: 't-yili', order: 1 }); });
    await recover(store, /循環/, ['移到最上層']);
    const now = nodesOf(mock.read(TOC));
    assert.deepEqual([now.get('t-yili').parent, now.get('t-qita').parent], [null, 't-yili']);
});

test('把段落與節點放進別處剛刪掉的節點：擋下，另選位置後可存', async () => {
    const { store, mock } = await world();
    await manage.placeMany(store, [segmentId(30)], 't-shenghuo');
    manage.reparentNode(store, 't-xiuxin-01', 't-shenghuo');
    changeToc(mock, (nodes, by, doc) => { doc.nodes = nodes.filter((n) => n.id !== 't-shenghuo'); });
    await recover(store, /上層不存在/, ['移到最上層', '選擇新位置']);
    assert.equal(nodesOf(mock.read(TOC)).get('t-xiuxin-01').parent, null);
    assert.equal(segs(mock.read(pathOf(SESSIONS[2]))).get(segmentId(30)).toc.new, 't-qita');
});

test('刪除節點的同時，別人把段落放進去：不存成斷掉的參照', async () => {
    const { store, mock } = await world();
    const id = manage.addNode(store, 't-xiuxin', '暫時');
    await store.save(never);
    assert.equal(manage.removeNode(store, id), '');
    const path = pathOf(SESSIONS[2]);
    mock.push({ [path]: edited(mock.read(path), segmentId(30), (s) => { s.toc.new = id; s.toc.new_order = 1; }) });
    await recover(store, /仍有段落使用/, ['放回這個節點']);
    assert.ok(mock.read(TOC).includes(id));
    assert.equal(store.drafts.size, 0);
});

test('節點內多選排序與搬移', async () => {
    const { store } = await world();
    await manage.orderMany(store, 't-xiaoye-01', [segmentId(5)], segmentId(4));
    assert.deepEqual(store.inNode('t-xiaoye-01').map((r) => r.id), [5, 4].map(segmentId));
    assert.equal(await manage.placeMany(store, [segmentId(4), segmentId(5)], 't-xiuxin-01'), 2);
    assert.deepEqual(store.inNode('t-xiuxin-01').map((r) => r.order), [1, 2]);
});

// ---- 發布與文字 ----

test('未發布數量', async () => {
    const files = fixture();
    const site = new Map(files);
    const { store, mock } = await world({ site });
    assert.equal((await unpublished(store)).state, 'none');
    site.set('qa2/build_manifest.json', '{}');
    assert.equal((await unpublished(store)).state, 'unknown');
    site.set('qa2/build_manifest.json', JSON.stringify({ source_commit: 'f'.repeat(40) }));
    assert.equal((await unpublished(store)).state, 'unknown');
    site.set('qa2/build_manifest.json', JSON.stringify({ source_commit: mock.first }));
    assert.deepEqual((await unpublished(store)).segments, []);
    await type(store, segmentId(1), '改');
    await type(store, segmentId(30), '改');
    manage.addNode(store, 't-xiuxin', '新');
    await store.save(never);
    const result = await unpublished(store);
    assert.deepEqual(result.segments, [{ id: segmentId(1), units: ['書稿'] }, { id: segmentId(30), units: ['書稿'] }]);
    assert.deepEqual(result.docs, ['toc/new.json']);
    assert.equal((await unpublished(store, { limit: 1 })).state, 'many');
});

test('差異可以還原出兩邊的文字', () => {
    let seed = 7;
    const random = (n) => (seed = (seed * 48271) % 2147483647) % n;
    for (let i = 0; i < 200; i++) {
        const a = Array.from({ length: random(60) }, () => '的了是，。𠮷'[random(6)] || '𠮷').join('');
        const b = Array.from(a).filter(() => random(4)).join('') + '新'.repeat(random(3));
        const parts = diff(a, b);
        assert.equal(parts.filter((p) => p.op !== '+').map((p) => p.text).join(''), a);
        assert.equal(parts.filter((p) => p.op !== '-').map((p) => p.text).join(''), b);
    }
    const long = '很長的一段文字，'.repeat(900);
    const start = performance.now();
    diff(long, long.replaceAll('一段', '兩段') + '尾');
    assert.ok(performance.now() - start < 3000);
});

test('繁體例外以前後文定位，找不到就回報', () => {
    const text = '頭髮很長，頭發白了，頭發白了。';
    const at = text.lastIndexOf('發');
    const o = makeOverride(text, 'book.a', at, at + 1, '髮');
    assert.equal(applyOverrides(text, 'book.a', [o]).text, '頭髮很長，頭發白了，頭髮白了。');
    assert.equal(applyOverrides('完全不同', 'book.a', [o]).lost.length, 1);
});

test('blob 雜湊與 git 相同', async () => {
    assert.equal(await blobSha('hello\n'), 'ce013625030ba8dba906f756967f9e9ca394464a');
});
