// GitHub 存取：讀 main 的最新內容，並用 Git Data API 把多個檔案合成一次提交。

const TREE_BYTES = 2_000_000;   // 單一請求的內容上限；超過就分成幾次建立樹，仍只有一次提交

export class GitHubError extends Error {
    constructor(kind, message, extra = {}) {
        super(message);
        this.name = 'GitHubError';
        this.kind = kind;       // auth | forbidden | rate | conflict | missing | invalid | server | network
        Object.assign(this, extra);
    }
}

// 伺服器訊息或例外文字進入畫面、紀錄之前一律先過這裡。
export function redact(text, token = '') {
    const clean = String(text).replace(/\b(gh[a-z]_|github_pat_)\w+/g, '‹權杖›');
    return token ? clean.split(token).join('‹權杖›') : clean;
}

export async function blobSha(text) {
    const body = new TextEncoder().encode(text);
    const head = new TextEncoder().encode(`blob ${body.length}\0`);
    const all = new Uint8Array(head.length + body.length);
    all.set(head);
    all.set(body, head.length);
    const hash = await crypto.subtle.digest('SHA-1', all);
    return Array.from(new Uint8Array(hash), (b) => b.toString(16).padStart(2, '0')).join('');
}

const clock = (d) => d.toLocaleTimeString('zh-TW', { hour: '2-digit', minute: '2-digit' });

export class GitHub {
    #getToken;
    #replaced = new Set();      // 已知被後續提交取代的舊提交，用來認出 GitHub 回傳的過期結果
    #current = null;

    constructor({ api, owner, repo, branch, getToken, fetch = globalThis.fetch.bind(globalThis), onRate = () => {} }) {
        Object.assign(this, { api, branch, fetch, onRate, base: `${api}/repos/${owner}/${repo}` });
        this.#getToken = getToken;
    }

    async request(method, path, body) {
        const token = this.#getToken();
        let response;
        try {
            response = await this.fetch(this.base + path, {
                method,
                headers: {
                    Accept: 'application/vnd.github+json',
                    'X-GitHub-Api-Version': '2022-11-28',
                    ...(token ? { Authorization: `Bearer ${token}` } : {}),
                    ...(body ? { 'Content-Type': 'application/json' } : {}),
                },
                body: body && JSON.stringify(body),
                cache: 'no-store',
                credentials: 'omit',
                redirect: 'error',
                referrerPolicy: 'no-referrer',
                signal: AbortSignal.timeout(90_000),
            });
        } catch {
            throw new GitHubError('network', '連不上 GitHub，請檢查網路後再試。修改仍保存在這台裝置。');
        }
        const header = (name) => response.headers.get(name);
        const reset = new Date(Number(header('x-ratelimit-reset')) * 1000);
        if (header('x-ratelimit-remaining') !== null) {
            this.onRate({ remaining: Number(header('x-ratelimit-remaining')), limit: Number(header('x-ratelimit-limit')), reset });
        }
        const data = await response.json().catch(() => null);
        if (response.ok) return data;
        throw this.#problem(response.status, data, header, reset, token);
    }

    #problem(status, data, header, reset, token) {
        const said = redact(data?.message || '', token);
        if (status === 401) return new GitHubError('auth', '權杖無效或已過期，請重新輸入。', { status });
        const wait = Number(header('retry-after'));
        if (status === 429 || (status === 403 && (header('x-ratelimit-remaining') === '0' || wait || /rate limit/i.test(said)))) {
            const until = wait ? new Date(Date.now() + wait * 1000) : reset;
            const when = Number.isNaN(until.getTime()) ? '稍後' : `${clock(until)} 之後`;
            const hint = token ? '' : '沒有權杖時每小時只有 60 次，輸入權杖可提高額度。';
            return new GitHubError('rate', `GitHub 額度用完，請在${when}再試。${hint}`, { status, until });
        }
        if (status === 403) return new GitHubError('forbidden', '這個權杖沒有寫入權限，請確認已開啟此 repo 的 Contents 讀寫。', { status });
        if (status === 404) return new GitHubError('missing', '找不到資料，或權杖沒有此 repo 的權限。', { status });
        if (status === 409) return new GitHubError('conflict', 'GitHub 上的內容剛剛有變動。', { status });
        if (status === 422) return new GitHubError(/fast.?forward/i.test(said) ? 'conflict' : 'invalid', `GitHub 不接受這次資料：${said}`, { status });
        return new GitHubError('server', `GitHub 暫時無法處理（${status}），請稍後再試。`, { status });
    }

    async head() {
        const ref = await this.request('GET', `/git/ref/heads/${this.branch}`);
        const sha = ref.object.sha;
        if (this.#current && (sha === this.#current.commit || this.#replaced.has(sha))) return this.#current;
        const commit = await this.request('GET', `/git/commits/${sha}`);
        return this.#advance({ commit: sha, tree: commit.tree.sha });
    }

    #advance(head) {
        if (this.#current) this.#replaced.add(this.#current.commit);
        this.#current = head;
        return head;
    }

    // 回傳 folder 底下所有檔案：路徑 → blob sha。
    async list(head, folder) {
        let tree = head.tree;
        for (const name of folder.split('/').filter(Boolean)) {
            const found = (await this.request('GET', `/git/trees/${tree}`)).tree.find((e) => e.path === name && e.type === 'tree');
            if (!found) throw new GitHubError('missing', `main 上還沒有 ${folder}。`);
            tree = found.sha;
        }
        const all = await this.request('GET', `/git/trees/${tree}?recursive=1`);
        if (all.truncated) throw new GitHubError('server', 'GitHub 回傳的檔案清單不完整。');
        return new Map(all.tree.filter((e) => e.type === 'blob').map((e) => [folder + e.path, e.sha]));
    }

    async listAt(sha, folder) {
        const commit = await this.request('GET', `/git/commits/${sha}`);
        return this.list({ tree: commit.tree.sha }, folder);
    }

    async blob(sha) {
        const data = await this.request('GET', `/git/blobs/${sha}`);
        return new TextDecoder().decode(Uint8Array.from(atob(data.content.replace(/\s/g, '')), (c) => c.charCodeAt(0)));
    }

    // files：路徑 → 文字。head 已不是最新時丟出 conflict，不強制覆蓋。
    async commit(head, files, message) {
        const token = this.#getToken();
        if (!token) throw new GitHubError('auth', '尚未輸入權杖，無法儲存。');
        for (const text of [message, ...files.values()]) {
            if (text.includes(token) || redact(text) !== text) {
                throw new GitHubError('invalid', '內容裡有一段看起來是 GitHub 權杖，已停止儲存。請先把它刪除。');
            }
        }
        let tree = head.tree;
        for (const group of split(files)) {
            const made = await this.request('POST', '/git/trees', {
                base_tree: tree,
                tree: group.map(([path, content]) => ({ path, mode: '100644', type: 'blob', content })),
            });
            tree = made.sha;
        }
        const commit = await this.request('POST', '/git/commits', { message, tree, parents: [head.commit] });
        try {
            await this.request('PATCH', `/git/refs/heads/${this.branch}`, { sha: commit.sha, force: false });
        } catch (error) {
            // 回應遺失時，提交可能其實已經成功。
            if (error.kind !== 'network' && error.kind !== 'server') throw error;
            const ref = await this.request('GET', `/git/ref/heads/${this.branch}`).catch(() => { throw error; });
            if (ref.object.sha !== commit.sha) throw error;
        }
        return this.#advance({ commit: commit.sha, tree });
    }

    async checkToken() {
        const repo = await this.request('GET', '');
        if (repo.permissions && !repo.permissions.push) {
            throw new GitHubError('forbidden', '這個權杖只能讀取，不能儲存。請開啟此 repo 的 Contents 讀寫。');
        }
    }
}

function split(files) {
    const groups = [];
    let size = Infinity;
    for (const entry of files) {
        const bytes = entry[1].length * 3;
        if (size + bytes > TREE_BYTES) {
            groups.push([]);
            size = 0;
        }
        groups.at(-1).push(entry);
        size += bytes;
    }
    return groups;
}
