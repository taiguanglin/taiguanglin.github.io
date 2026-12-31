// 畫面與資料之間唯一的入口：遠端內容、快取、摘要索引、草稿、儲存。
import { DATA, TAGS_PATH, TOC_PATH } from './config.js';
import { SUMMARY_VERSION, Toc, clone, same, summarize, summary } from './model.js';
import { readItem, writeItem } from './merge.js';
import { CACHES } from './db.js';
import { draftKey } from './drafts.js';
import { blobSha } from './github.js';
import { saveDrafts } from './save.js';

const SEGMENTS = DATA + 'segments/';
const KEEP = 16;            // 記憶體裡保留幾場完整內容
const WORKERS = 4;
const UNDO = 200;

export class Store {
    #handlers = new Map();
    #sessions = new Map();
    #loading = new Map();
    #undo = [];
    #cacheOff = false;
    #indexing = null;
    #pinned = '';

    head = null;
    listing = new Map();
    sums = new Map();
    rows = new Map();
    toc = new Toc([]);
    tags = [];
    missing = [];           // 索引時讀不到的場次
    offline = false;
    saving = false;

    // fetchSite(path) → 同站檔案的文字或 null；dumps 與 schemas 見 save.js。
    constructor({ github, db, drafts, fetchSite, dumps, schemas }) {
        Object.assign(this, { github, db, drafts, fetchSite, dumps, schemas });
        this.remote = { toc: { name: 'new', nodes: [] }, tag: { tags: [] } };
    }

    on(type, handler) {
        this.#handlers.set(type, [...(this.#handlers.get(type) || []), handler]);
    }
    emit(type, detail) { (this.#handlers.get(type) || []).forEach((h) => h(detail)); }

    // 草稿寫不進去時，先把可重新下載的快取讓出來。
    async freeSpace() {
        this.#cacheOff = true;
        await this.db.clear(CACHES);
    }

    // 首次索引會連續寫入 23 MB，讀取要排在寫入之後；還沒寫完的檔案直接從這裡取。
    #writing = new Map();

    async #cache(store, record) {
        if (this.#cacheOff) return;
        if (store === 'files') this.#writing.set(record.path, record);
        await this.db.write(store, [record]).catch(() => { this.#cacheOff = true; });
        if (this.#writing.get(record.path) === record) this.#writing.delete(record.path);
    }

    // ---- 讀取 ----

    async start() {
        for (const record of await this.db.all('summaries').catch(() => [])) {
            if (record.version === SUMMARY_VERSION) this.sums.set(record.path, record);
        }
        await this.refresh();
    }

    async refresh() {
        let head;
        let listing;
        try {
            head = await this.github.head();
            if (head.commit === this.head?.commit && !this.offline) return false;
            listing = await this.github.list(head, DATA);
            this.offline = false;
        } catch (error) {
            const last = this.head ? null : await this.db.get('meta', 'head').catch(() => null);
            if (!last) throw error;
            ({ head, listing } = last);
            this.offline = true;
            this.emit('problem', error);
        }
        await this.#adopt(head, listing);
        return true;
    }

    async #adopt(head, listing) {
        this.head = head;
        this.listing = listing;
        this.#cache('meta', { key: 'head', head, listing });
        await this.#loadDocs();
        this.#showKnownRows();
        this.emit('remote');
        this.index().then(() => this.#clearSaved()).catch((error) => this.emit('problem', error));
    }

    async text(path, sha = this.listing.get(path)) {
        const cached = this.#writing.get(path) || await this.db.get('files', path).catch(() => null);
        if (cached?.sha === sha) return cached.text;
        // Pages 上的檔案若與 main 相同就直接用，省下 API 額度；不同才向 GitHub 讀。
        let text = await this.fetchSite(path);
        if (text === null || await blobSha(text) !== sha) text = await this.github.blob(sha);
        this.#cache('files', { path, sha, text });
        return text;
    }

    async session(path) {
        const sha = this.listing.get(path);
        const held = this.#sessions.get(path);
        if (held?.sha === sha) {
            this.#sessions.delete(path);
            this.#sessions.set(path, held);
            return held.session;
        }
        const key = path + sha;
        if (!this.#loading.has(key)) {
            this.#loading.set(key, this.text(path, sha).then((text) => {
                const session = JSON.parse(text);
                this.#sessions.set(path, { sha, session });
                this.#evict();
                if (this.sums.get(path)?.sha !== sha) this.#addRows(path, sha, session);
                return session;
            }).finally(() => this.#loading.delete(key)));
        }
        return this.#loading.get(key);
    }

    // 正在校對的那一場不可移出：打字當下要能同步寫入草稿。
    #evict() {
        for (const path of this.#sessions.keys()) {
            if (this.#sessions.size <= KEEP) return;
            if (path !== this.#pinned) this.#sessions.delete(path);
        }
    }

    async #loadDocs() {
        this.remote.toc = JSON.parse(await this.text(TOC_PATH));
        this.remote.tag = this.listing.has(TAGS_PATH) ? JSON.parse(await this.text(TAGS_PATH)) : { tags: [] };
        this.remote.tag.tags ||= [];
        this.#rebuildDocs();
    }

    #rebuildDocs() {
        const doc = { toc: { nodes: [...this.remote.toc.nodes] }, tag: { tags: [...this.remote.tag.tags] } };
        for (const d of this.drafts.values()) if (doc[d.kind]) writeItem(d.kind, doc[d.kind], d.id, d.mine);
        this.toc = new Toc(doc.toc.nodes);
        this.tags = doc.tag.tags;
        this.tagById = new Map(this.tags.map((t) => [t.id, t]));
    }

    // ---- 索引 ----

    #addRows(path, sha, session) {
        const record = { path, sha, version: SUMMARY_VERSION, rows: summarize(session, path) };
        this.sums.get(path)?.rows.forEach((r) => this.rows.delete(r.id));
        this.sums.set(path, record);
        this.#cache('summaries', record);
        this.#showRows(record);
    }

    #showRows(record) {
        for (const row of record.rows) {
            const draft = this.drafts.get(draftKey('segment', row.id));
            this.rows.set(row.id, draft ? this.#draftRow(row, draft) : row);
        }
    }

    #draftRow({ path, at, date, source }, draft) {
        return { ...summary(draft.mine, { path, at, date, source }), edited: true };
    }

    #refreshRow(id) {
        const row = this.rows.get(id);
        if (!row) return;
        const draft = this.drafts.get(draftKey('segment', id));
        this.rows.set(id, draft ? this.#draftRow(row, draft) : this.sums.get(row.path).rows[row.at]);
    }

    // 內容已變的場次先沿用舊摘要，重新索引後才換掉，清單不會忽然缺一塊。
    #showKnownRows() {
        this.rows.clear();
        for (const [path, record] of this.sums) if (this.listing.has(path)) this.#showRows(record);
    }

    get paths() { return [...this.listing.keys()].filter((p) => p.startsWith(SEGMENTS)).sort(); }
    get ready() { return this.paths.every((p) => this.sums.get(p)?.sha === this.listing.get(p)); }

    // 補齊每一場的摘要。重複呼叫會共用同一輪；listing 改變時自動再跑一輪。
    async index() {
        while (!this.ready) {
            this.#indexing ||= this.#indexOnce().finally(() => { this.#indexing = null; });
            await this.#indexing;
        }
        this.emit('indexed');
    }

    async #indexOnce() {
        const all = this.paths;
        const todo = all.filter((p) => this.sums.get(p)?.sha !== this.listing.get(p));
        let done = all.length - todo.length;
        this.missing = [];
        let failure = null;
        const work = async (most = Infinity) => {
            for (let n = 0; n < most && todo.length && !failure; n++) {
                const path = todo.shift();
                const sha = this.listing.get(path);
                try {
                    this.#addRows(path, sha, JSON.parse(await this.text(path, sha)));
                } catch (error) {
                    failure = error;
                }
                this.emit('progress', { done: ++done, total: all.length });
                await new Promise((resolve) => setTimeout(resolve));     // 讓出畫面
            }
        };
        await work(1);      // 最早的一場先完成，開頁時才會從佇列的第一段開始
        await Promise.all(Array.from({ length: WORKERS }, () => work()));
        if (failure) {
            this.missing = all.filter((p) => this.sums.get(p)?.sha !== this.listing.get(p));
            throw failure;
        }
    }

    // 上次儲存其實已成功（例如存到一半關閉分頁）時，草稿與遠端相同，不必再存一次。
    async #clearSaved() {
        const done = [];
        for (const d of this.drafts.values()) {
            if (d.sha === (this.listing.get(d.path) || null)) continue;
            const doc = d.kind === 'segment' ? await this.session(d.path) : this.remote[d.kind];
            if (same(readItem(d.kind, doc, d.id), d.mine)) done.push(d.key);
        }
        if (!done.length) return;
        this.drafts.setMany([], done);
        this.#rebuildDocs();
        done.forEach((key) => this.#refreshRow(key.slice(key.indexOf(':') + 1)));
        this.emit('change', {});
    }

    // ---- 段落 ----

    async open(id) {
        const row = this.rows.get(id);
        if (!row) return null;
        const session = await this.session(row.path);
        return this.view(id, session);
    }

    pin(id) { this.#pinned = this.rows.get(id)?.path || ''; }

    // 已載入的段落：目前內容、改動前內容，以及套用草稿後的整場。
    view(id, session) {
        const path = this.rows.get(id).path;
        session ||= this.#sessions.get(path)?.session;
        if (!session) return null;
        const draft = this.drafts.get(draftKey('segment', id));
        const remote = readItem('segment', session, id);
        return {
            path, session, seg: draft?.mine ?? remote, base: draft?.base ?? remote, edited: !!draft,
            now: { ...session, segments: session.segments.map((s) => this.drafts.get(draftKey('segment', s.id))?.mine ?? s) },
        };
    }

    // fn(seg, base) 直接修改 seg；回傳非空字串代表不能改，不留下任何變動。
    edit(id, fn, group = '') {
        const { seg, base, path } = this.view(id);
        const mine = clone(seg);
        const stop = fn(mine, base);
        if (stop) return stop;
        if (!same(seg, mine)) this.#put([{ kind: 'segment', id, path, base, mine }], group && group + id);
        return '';
    }

    async editMany(ids, fn, also = []) {
        const changes = [...also];
        const byPath = Map.groupBy(ids.filter((id) => this.rows.has(id)), (id) => this.rows.get(id).path);
        for (const [path, list] of byPath) {
            const session = await this.session(path);
            for (const id of list) {
                const { seg, base } = this.view(id, session);
                const mine = clone(seg);
                fn(mine, base);
                if (!same(seg, mine)) changes.push({ kind: 'segment', id, path, base: clone(base), mine });
            }
        }
        this.#put(changes);
        return changes.length - also.length;
    }

    // 目錄節點或標籤的修改；mine 為 null 代表刪除。
    docChange(kind, id, mine) {
        const draft = this.drafts.get(draftKey(kind, id));
        const base = draft ? draft.base : readItem(kind, this.remote[kind], id);
        return { kind, id, path: kind === 'toc' ? TOC_PATH : TAGS_PATH, base, mine };
    }
    editDocs(changes) { this.#put(changes); }

    inNode(id) {
        return [...this.rows.values()].filter((r) => r.toc === id)
            .sort((a, b) => ((a.order ?? Infinity) - (b.order ?? Infinity) || 0) || (a.path < b.path ? -1 : a.path > b.path ? 1 : a.at - b.at));
    }
    nextOrder(id) { return this.inNode(id).reduce((max, r) => Math.max(max, r.order ?? 0), 0) + 1; }
    count(kind, id) {
        let n = 0;
        for (const r of this.rows.values()) if (kind === 'toc' ? r.toc === id : r.tags.includes(id)) n++;
        return n;
    }

    #put(changes, group = '') {
        if (!changes.length) return;
        if (!group || this.#undo.at(-1)?.group !== group) {
            this.#undo.push({ group, before: changes.map(({ kind, id }) => [draftKey(kind, id), this.drafts.get(draftKey(kind, id))]) });
            if (this.#undo.length > UNDO) this.#undo.shift();
        }
        this.#write(changes.map((c) => [draftKey(c.kind, c.id), same(c.base, c.mine) ? null
            : { ...c, key: draftKey(c.kind, c.id), sha: this.drafts.get(draftKey(c.kind, c.id))?.sha ?? this.listing.get(c.path) ?? null }]));
    }

    #write(entries) {
        if (entries.length === 1) {
            const [key, draft] = entries[0];
            if (draft) this.drafts.set(draft);
            else this.drafts.delete(key);
        } else {
            this.drafts.setMany(entries.map((e) => e[1]).filter(Boolean), entries.filter((e) => !e[1]).map((e) => e[0]));
        }
        if (entries.some(([key]) => !key.startsWith('segment:'))) this.#rebuildDocs();
        const ids = entries.map(([key]) => key.slice(key.indexOf(':') + 1));
        ids.forEach((id) => this.#refreshRow(id));
        this.emit('change', { ids });
    }

    breakUndoGroup() { if (this.#undo.length) this.#undo.at(-1).group = ''; }

    undo() {
        const last = this.#undo.pop();
        if (!last) return null;
        this.#write(last.before.map(([key, draft]) => [key, draft ? { ...draft } : null]));
        const key = last.before.find(([k]) => k.startsWith('segment:'))?.[0];
        return { id: last.before.length === 1 && key ? key.slice(8) : null };
    }

    revert(id) {
        const key = draftKey('segment', id);
        const draft = this.drafts.get(key);
        if (!draft) return;
        this.#undo.push({ group: '', before: [[key, draft]] });
        this.#write([[key, null]]);
    }

    // ---- 儲存 ----

    async save(ask) {
        if (this.saving) throw new Error('正在儲存，請稍候。');
        this.saving = true;
        this.emit('saving', true);
        try {
            await this.drafts.flush();
            const before = new Map(this.drafts.values().map((d) => [d.key, d]));
            const result = await saveDrafts({
                github: this.github, folder: DATA, drafts: [...before.values()], ask,
                readFile: (path, sha) => this.text(path, sha),
                dumps: this.dumps, schemas: this.schemas,
                usage: (listing, docs) => this.#usage(listing, docs),
            });
            await this.#settle(before, result);
            return result;
        } finally {
            this.saving = false;
            this.emit('saving', false);
        }
    }

    async #settle(before, { head, listing, files, saved, dropped }) {
        const next = new Map(listing);
        for (const [path, text] of files) {
            const sha = await blobSha(text);
            next.set(path, sha);
            this.#cache('files', { path, sha, text });
            if (path.startsWith(SEGMENTS)) this.#addRows(path, sha, JSON.parse(text));
        }

        const keep = [];
        const remove = [];
        for (const { draft, value } of saved) {
            const now = this.drafts.get(draft.key);
            const old = before.get(draft.key);
            if (!now) continue;
            if (now.mine === old.mine) remove.push(draft.key);
            // 儲存途中又改了：接著改的部分以剛存好的版本為基準。內容經過合併時保留舊基準，下次再比對。
            else if (draft.mine === old.mine) keep.push({ ...now, base: value, sha: next.get(now.path) });
        }
        if (dropped.length) {
            const at = Date.now();
            await this.db.write('archive', dropped.map((d, i) => ({ at: at + i / 1000, draft: before.get(d.key) })));
            remove.push(...dropped.map((d) => d.key));
        }
        await this.drafts.setMany(keep, remove);
        this.#undo = [];
        await this.#adopt(head, next);
        this.emit('change', {});
    }

    async #usage(listing, docs) {
        const stale = [...listing.keys()].filter((p) => p.startsWith(SEGMENTS) && !docs.has(p) && this.sums.get(p)?.sha !== listing.get(p));
        for (const path of stale) this.#addRows(path, listing.get(path), JSON.parse(await this.text(path, listing.get(path))));
        const nodes = new Set();
        const tags = new Set();
        const add = (toc, list) => {
            if (toc) nodes.add(toc);
            list.forEach((t) => tags.add(t));
        };
        for (const path of listing.keys()) {
            if (!path.startsWith(SEGMENTS)) continue;
            if (docs.has(path)) docs.get(path).doc.segments.forEach((s) => add(s.toc.new, s.tags));
            else this.sums.get(path).rows.forEach((r) => add(r.toc, r.tags));
        }
        return { nodes, tags };
    }
}
