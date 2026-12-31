// 本機草稿。一筆 = { key, kind, id, path, base, mine, updatedAt }。
//
// 寫入分兩層：每次修改先同步寫進 localStorage（只有正在改的那幾筆，約數 KB），
// 再合併寫進 IndexedDB，成功後刪掉前者。IndexedDB 沒有同步寫法，少了第一層，
// 打完字立刻關閉分頁就會遺失最後幾個字。
// 任何一層失敗都不丟例外、不擋編輯與存檔，只透過 onState 告知畫面。

const PREFIX = 'qa2admin:draft:';
const WAIT = 400;

export const draftKey = (kind, id) => `${kind}:${id}`;

export class Drafts {
    #db;
    #local;
    #freeSpace;
    #onState;
    #dirty = new Set();
    #journaled = new Set();
    #tail = Promise.resolve();
    #timer = null;
    state = 'ok';           // ok | backup（只在 localStorage）| failed（只在記憶體）

    constructor({ db, local, freeSpace = async () => {}, onState = () => {} }) {
        this.#db = db;
        this.#local = local;
        this.#freeSpace = freeSpace;
        this.#onState = onState;
        this.map = new Map();
    }

    async load() {
        const stored = await this.#db.all('drafts').catch((error) => {
            this.#setState('backup', error);
            return [];
        });
        stored.forEach((d) => this.map.set(d.key, d));
        for (const draft of this.#readLocal()) {
            const known = this.map.get(draft.key);
            if (known && known.updatedAt > draft.updatedAt) continue;
            if (draft.deleted) this.map.delete(draft.key);
            else this.map.set(draft.key, draft);
            this.#journaled.add(draft.key);
            this.#dirty.add(draft.key);
        }
        await this.flush();
    }

    #readLocal() {
        const out = [];
        try {
            for (let i = 0; i < this.#local.length; i++) {
                const key = this.#local.key(i);
                if (key.startsWith(PREFIX)) out.push(JSON.parse(this.#local.getItem(key)));
            }
        } catch { /* 讀不到就只用 IndexedDB 的內容 */ }
        return out.filter((d) => d?.key);
    }

    #journal(key, value) {
        try {
            this.#local.setItem(PREFIX + key, JSON.stringify(value));
            this.#journaled.add(key);
        } catch {
            // 舊的備份留著反而會在下次開啟時蓋掉新內容。
            this.#forget(key);
        }
    }

    #forget(key) {
        if (!this.#journaled.delete(key)) return;
        try { this.#local.removeItem(PREFIX + key); } catch { /* 移除不會因額度失敗 */ }
    }

    get(key) { return this.map.get(key); }
    get size() { return this.map.size; }
    values() { return [...this.map.values()]; }

    set(draft) {
        draft.updatedAt = Date.now();
        this.map.set(draft.key, draft);
        this.#dirty.add(draft.key);
        this.#journal(draft.key, draft);
        this.#schedule();
    }

    delete(key) {
        if (!this.map.delete(key)) return;
        this.#dirty.add(key);
        this.#journal(key, { key, deleted: true, updatedAt: Date.now() });
        this.#schedule();
    }

    // 一次改很多筆時直接寫 IndexedDB，localStorage 放不下。
    setMany(drafts, deletes = []) {
        const now = Date.now();
        for (const d of drafts) {
            d.updatedAt = now;
            this.map.set(d.key, d);
            this.#dirty.add(d.key);
            this.#forget(d.key);
        }
        for (const key of deletes) {
            this.map.delete(key);
            this.#dirty.add(key);
            this.#forget(key);
        }
        return this.flush();
    }

    #schedule() {
        this.#timer ||= setTimeout(() => this.flush(), WAIT);
    }

    // 回傳的 promise 永不 reject。
    flush() {
        clearTimeout(this.#timer);
        this.#timer = null;
        this.#tail = this.#tail.then(() => this.#write());
        return this.#tail;
    }

    async #write() {
        const keys = [...this.#dirty];
        if (!keys.length) return;
        this.#dirty.clear();
        const puts = keys.filter((k) => this.map.has(k)).map((k) => this.map.get(k));
        const deletes = keys.filter((k) => !this.map.has(k));
        try {
            try {
                await this.#db.write('drafts', puts, deletes);
            } catch {
                await this.#freeSpace();
                await this.#db.write('drafts', puts, deletes);
            }
        } catch (error) {
            keys.forEach((k) => this.#dirty.add(k));
            const missing = keys.filter((k) => !this.#journaled.has(k));
            missing.forEach((k) => this.#journal(k, this.map.get(k) || { key: k, deleted: true, updatedAt: Date.now() }));
            this.#setState(keys.every((k) => this.#journaled.has(k)) ? 'backup' : 'failed', error);
            return;
        }
        for (const key of keys) if (!this.#dirty.has(key)) this.#forget(key);
        if (!this.#dirty.size) this.#setState('ok');
    }

    #setState(state, error) {
        const changed = state !== this.state;
        this.state = state;
        if (changed || state !== 'ok') this.#onState(state, error?.name || '');
    }
}
