// 記憶體裡的假 GitHub：只實作管理頁用到的 Git Data API，行為比照官方文件。
// 儲存只改記憶體，程式結束就消失。
import { createHash } from 'node:crypto';

const sha1 = (data) => createHash('sha1').update(data).digest('hex');
const blobSha = (text) => sha1(`blob ${Buffer.byteLength(text)}\0${text}`);

export class MockGitHub {
    blobs = new Map();
    trees = new Map();          // sha → Map(相對路徑 → blob sha)
    commits = new Map();
    log = [];                   // 每次請求 { method, path, headers, body, status }
    faults = [];                // { method, match, status, body, headers, times, drop, before }
    limit = 5000;
    used = 0;

    constructor(files, { token = 'test-token' } = {}) {
        this.token = token;
        const tree = new Map([...files].map(([path, text]) => [path, this.#blob(text)]));
        this.head = this.#commit({ tree: this.#tree(tree), parents: [], message: '初始資料' });
        this.first = this.head;
    }

    #blob(text) {
        const sha = blobSha(text);
        this.blobs.set(sha, text);
        return sha;
    }
    #tree(map) {
        const sha = sha1('tree' + JSON.stringify([...map].sort()));
        this.trees.set(sha, map);
        return sha;
    }
    #commit(commit) {
        const sha = sha1('commit' + this.commits.size + JSON.stringify(commit));
        this.commits.set(sha, commit);
        return sha;
    }

    files(sha = this.head) { return this.trees.get(this.commits.get(sha).tree); }
    read(path, sha = this.head) { return this.blobs.get(this.files(sha).get(path)); }
    // 從 head 往回數的提交，新到舊。
    history() {
        const out = [];
        for (let at = this.head; at; at = this.commits.get(at).parents[0]) out.push(at);
        return out;
    }
    changed(sha) {
        const now = this.files(sha);
        const before = this.files(this.commits.get(sha).parents[0]);
        return [...new Set([...now.keys(), ...before.keys()])].filter((p) => now.get(p) !== before.get(p)).sort();
    }

    // 模擬另一台裝置的提交。
    push(changes, message = '另一台裝置') {
        const map = new Map(this.files());
        for (const [path, text] of Object.entries(changes)) {
            if (text === null) map.delete(path);
            else map.set(path, this.#blob(text));
        }
        this.head = this.#commit({ tree: this.#tree(map), parents: [this.head], message });
        return this.head;
    }

    handle({ method, path, headers, body }) {
        const entry = { method, path, headers, body };
        this.log.push(entry);
        const fault = this.faults.find((f) => f.method === method && path.includes(f.match));
        if (fault) {
            fault.before?.();
            if (!(--fault.times > 0)) this.faults.splice(this.faults.indexOf(fault), 1);
        }
        this.used++;
        const rate = { 'x-ratelimit-limit': this.limit, 'x-ratelimit-remaining': Math.max(0, this.limit - this.used), 'x-ratelimit-reset': Math.floor(Date.now() / 1000) + 1800 };
        let result;
        if (fault?.status) result = [fault.status, fault.body || { message: 'fault' }];
        else if (this.used > this.limit) result = [403, { message: 'API rate limit exceeded' }];
        else result = this.#route(method, path, headers.authorization, body && JSON.parse(body));
        entry.status = result[0];
        return { status: result[0], body: result[1], headers: { ...rate, ...fault?.headers }, drop: !!fault?.drop };
    }

    #route(method, path, auth, body) {
        if (auth && auth !== `Bearer ${this.token}`) return [401, { message: 'Bad credentials' }];
        if (method !== 'GET' && !auth) return [404, { message: 'Not Found' }];
        const [, rest] = path.split(/^\/repos\/[^/]+\/[^/?]+/);
        if (rest === '') return [200, { permissions: { push: !!auth } }];
        const at = (pattern) => rest.match(pattern)?.[1];

        if (method === 'GET' && at(/^\/git\/ref\/heads\/(main)$/)) return [200, { object: { sha: this.head, type: 'commit' } }];
        if (method === 'GET' && at(/^\/git\/commits\/(\w+)$/)) {
            const commit = this.commits.get(at(/^\/git\/commits\/(\w+)$/));
            return commit ? [200, { tree: { sha: commit.tree }, parents: commit.parents, message: commit.message }] : [404, { message: 'Not Found' }];
        }
        if (method === 'GET' && at(/^\/git\/blobs\/(\w+)$/)) {
            const text = this.blobs.get(at(/^\/git\/blobs\/(\w+)$/));
            return text === undefined ? [404, { message: 'Not Found' }] : [200, { encoding: 'base64', content: Buffer.from(text).toString('base64').replace(/(.{60})/g, '$1\n') }];
        }
        if (method === 'GET' && at(/^\/git\/trees\/(\w+)/)) return this.#listTree(at(/^\/git\/trees\/(\w+)/), rest.includes('recursive=1'));
        if (method === 'POST' && rest === '/git/trees') {
            if (!this.trees.has(body.base_tree)) return [404, { message: 'Not Found' }];
            const map = new Map(this.trees.get(body.base_tree));
            for (const e of body.tree) {
                if (e.mode !== '100644' || e.type !== 'blob' || typeof e.content !== 'string') return [422, { message: 'Invalid tree info' }];
                map.set(e.path, this.#blob(e.content));
            }
            return [201, { sha: this.#tree(map) }];
        }
        if (method === 'POST' && rest === '/git/commits') {
            if (!this.trees.has(body.tree) || !body.parents.every((p) => this.commits.has(p))) return [422, { message: 'Tree SHA does not exist' }];
            return [201, { sha: this.#commit({ tree: body.tree, parents: body.parents, message: body.message }) }];
        }
        if (method === 'PATCH' && rest === '/git/refs/heads/main') {
            if (body.force) return [500, { message: '管理頁不可強制推送' }];
            if (!this.commits.has(body.sha)) return [422, { message: 'Object does not exist' }];
            if (this.commits.get(body.sha).parents[0] !== this.head) return [422, { message: 'Update is not a fast forward' }];
            this.head = body.sha;
            return [200, { object: { sha: body.sha } }];
        }
        return [404, { message: 'Not Found' }];
    }

    #listTree(sha, recursive) {
        const map = this.trees.get(sha) || (this.commits.has(sha) ? this.trees.get(this.commits.get(sha).tree) : null);
        if (!map) return [404, { message: 'Not Found' }];
        if (recursive) return [200, { truncated: false, tree: [...map].map(([path, blob]) => ({ path, type: 'blob', mode: '100644', sha: blob })) }];
        const folders = new Map();
        const tree = [];
        for (const [path, blob] of map) {
            const cut = path.indexOf('/');
            if (cut < 0) tree.push({ path, type: 'blob', mode: '100644', sha: blob });
            else {
                const name = path.slice(0, cut);
                if (!folders.has(name)) folders.set(name, new Map());
                folders.get(name).set(path.slice(cut + 1), blob);
            }
        }
        for (const [path, inner] of folders) tree.push({ path, type: 'tree', mode: '040000', sha: this.#tree(inner) });
        return [200, { truncated: false, tree }];
    }
}
