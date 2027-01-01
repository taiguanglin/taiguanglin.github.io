// 段落資料的規則與修改。全部是純函式，不碰 DOM、網路或儲存。

export const clone = (value) => (value === undefined ? undefined : structuredClone(value));

// 比較內容用；鍵的順序不影響結果。
export function stable(value) {
    if (Array.isArray(value)) return '[' + value.map(stable).join(',') + ']';
    if (value && typeof value === 'object') {
        return '{' + Object.keys(value).sort().map((k) => JSON.stringify(k) + ':' + stable(value[k])).join(',') + '}';
    }
    return value === undefined ? 'undefined' : JSON.stringify(value);
}
export const same = (a, b) => stable(a) === stable(b);

const two = (n) => String(n).padStart(2, '0');
export const stamp = (d = new Date()) => `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())} ${two(d.getHours())}:${two(d.getMinutes())}`;
export const round = (seconds) => Math.round(seconds * 1000) / 1000;

export const SOURCES = { main: '主頻道', wechat: '微信公眾號', tieba: '貼吧', guanwang: '官網' };
export const STATUS = { none: '尚無書稿', ai: 'AI 初稿', reviewed: '已校對' };
export const FLAGS = { privacy: '個資疑慮', unclear: '語意不清', low_confidence: '歸類信心低' };
export const UNFINISHED = '人工改稿，尚未通過';

// ---- 摘要：清單與佇列只靠這些欄位，不必把 23 MB 的段落都留在記憶體 ----

export const SUMMARY_VERSION = 1;

export function summarize(session, path) {
    return session.segments.map((seg, at) => summary(seg, { path, at, date: session.date, source: session.source }));
}

export function summary(seg, place) {
    const { book, audio } = seg;
    const tail = audio.tail;
    return {
        id: seg.id, n: seg.n, seq: seg.seq, ...place,
        name: seg.asker.name,
        text: (seg.verbatim.q || seg.verbatim.a).slice(0, 60),
        length: seg.verbatim.q.length + seg.verbatim.a.length,
        status: book.status,
        failed: book.status === 'ai' && !!book.checks && !book.checks.passed,
        // 範本匯入的段落是 reviewed，但沒有人在這裡看過，AI 標出的疑慮仍要列出。
        settled: book.status === 'reviewed' && !!book.reviewed_at,
        flags: seg.flags,
        tail: !!tail && !tail.checked_at && (tail.tier === 'R' || tail.suggested_end !== null),
        exclude: !!seg.publish.suggest_exclude,
        in_book: seg.publish.in_book,
        toc: seg.toc.new, order: seg.toc.new_order, tags: seg.tags,
    };
}

export const QUEUES = {
    todo: { label: '待校對（全部）', test: (r) => r.status !== 'reviewed' },
    ai: { label: '有書稿、待校對', test: (r) => r.status === 'ai' },
    failed: { label: '檢查未通過', test: (r) => r.failed },
    privacy: { label: '個資疑慮', test: (r) => r.flags.includes('privacy') && !r.settled },
    tail: { label: '結尾待確認', test: (r) => r.tail },
    exclude: { label: '建議不收', test: (r) => r.exclude && r.in_book && !r.settled },
    doubt: { label: '語意不清、歸類存疑', test: (r) => r.flags.some((f) => f !== 'privacy') && !r.settled },
    unplaced: { label: '還沒有目錄位置', test: (r) => !r.toc },
    edited: { label: '本機未儲存', test: (r) => !!r.edited },
    reviewed: { label: '已校對', test: (r) => r.status === 'reviewed' },
    all: { label: '全部段落', test: () => true },
};

const byDate = (a, b) => (a.path < b.path ? -1 : a.path > b.path ? 1 : a.at - b.at);
export const SORTS = {
    date: { label: '日期，舊到新', compare: () => byDate },
    recent: { label: '日期，新到舊', compare: () => (a, b) => (a.path < b.path ? 1 : a.path > b.path ? -1 : a.at - b.at) },
    toc: {
        label: '目錄順序',
        compare: (toc) => (a, b) => (toc.rank(a.toc) - toc.rank(b.toc))
            || ((a.order ?? Infinity) - (b.order ?? Infinity) || 0) || byDate(a, b),
    },
    short: { label: '短的先', compare: () => (a, b) => a.length - b.length || byDate(a, b) },
    long: { label: '長的先', compare: () => (a, b) => b.length - a.length || byDate(a, b) },
};

// tagName 把標籤代號換成名稱；尋找「#名稱」就是找有這個標籤的段落。
export function buildQueue(rows, { queue, sort, part, find }, toc, fold = (s) => s, tagName = () => '') {
    const words = fold((find || '').trim().toLowerCase()).split(/\s+/).filter(Boolean);
    const test = QUEUES[queue].test;
    const out = [];
    for (const row of rows) {
        if (!test(row)) continue;
        if (part && (part === 'none' ? toc.byId.has(row.toc) : toc.root(row.toc) !== part)) continue;
        if (words.length) {
            const hay = fold(`${row.id} #${row.n} ${row.path} ${row.name} ${row.text} ${(row.tags || []).map((t) => '#' + tagName(t)).join(' ')}`.toLowerCase());
            if (!words.every((w) => hay.includes(w))) continue;
        }
        out.push(row);
    }
    return out.sort(SORTS[sort].compare(toc)).map((r) => r.id);
}

export function progress(rows, toc) {
    const parts = new Map(toc.roots.map((n) => [n.id, { id: n.id, title: n.title, done: 0, total: 0 }]));
    const none = { id: 'none', title: '未歸類', done: 0, total: 0 };
    const all = { id: '', title: '全部', done: 0, total: 0 };
    for (const row of rows) {
        for (const p of [all, parts.get(toc.root(row.toc)) || none]) {
            p.total += 1;
            if (row.status === 'reviewed') p.done += 1;
        }
    }
    return [all, ...parts.values(), ...(none.total ? [none] : [])];
}

// ---- 目錄 ----

export class Toc {
    constructor(nodes) {
        this.nodes = nodes;
        this.byId = new Map(nodes.map((n) => [n.id, n]));
        this.kids = new Map();
        for (const n of nodes) {
            const key = this.byId.has(n.parent) ? n.parent : null;
            if (!this.kids.has(key)) this.kids.set(key, []);
            this.kids.get(key).push(n);
        }
        for (const list of this.kids.values()) list.sort((a, b) => a.order - b.order);
        this.roots = this.children(null);
        this.ordered = [];
        const walk = (list, depth) => list.forEach((node) => {
            this.ordered.push({ node, depth });
            walk(this.children(node.id), depth + 1);
        });
        walk(this.roots, 0);
        this.ranks = new Map(this.ordered.map(({ node }, i) => [node.id, i]));
    }
    children(id) { return this.kids.get(id) || []; }
    rank(id) { return this.ranks.get(id) ?? Number.MAX_SAFE_INTEGER; }
    trail(id) {
        const out = [];
        for (let at = this.byId.get(id); at && !out.includes(at); at = this.byId.get(at.parent)) out.unshift(at);
        return out;
    }
    root(id) { return this.trail(id)[0]?.id || null; }
    path(id) { return this.trail(id).map((n) => n.title).join(' › '); }
    inside(id, ancestor) { return this.trail(id).some((n) => n.id === ancestor); }
}

export function checkToc(nodes) {
    const errors = [];
    const byId = new Map(nodes.map((n) => [n.id, n]));
    if (byId.size !== nodes.length) errors.push('目錄節點代號重複');
    if (!nodes.some((n) => n.parent === null)) errors.push('至少要保留一個最上層節點');
    const slots = new Set();
    for (const node of nodes) {
        const seen = new Set();
        for (let at = node; at.parent !== null; at = byId.get(at.parent)) {
            if (seen.has(at.id) || !byId.has(at.parent)) {
                errors.push(`目錄節點 ${node.id} 的上層不存在或循環`);
                break;
            }
            seen.add(at.id);
        }
        const slot = `${node.parent} ${node.order}`;
        if (slots.has(slot)) errors.push(`${node.parent || '最上層'} 底下順序 ${node.order} 重複`);
        slots.add(slot);
    }
    return errors;
}

// 兩邊各自新增節點時，同層順序可能相同；只重排撞在一起的那一層。
export function spreadOrders(nodes) {
    const layers = new Map();
    nodes.forEach((n) => layers.set(n.parent, [...(layers.get(n.parent) || []), n]));
    for (const list of layers.values()) {
        if (new Set(list.map((n) => n.order)).size === list.length) continue;
        list.sort((a, b) => a.order - b.order).forEach((n, i) => { n.order = i + 1; });
    }
    return nodes;
}

// ---- 書稿 ----

// base 是還沒動過的版本：改回原樣時要完全還原，才不會留下只有時間不同的修改。
export function setBook(seg, base, field, value, now = stamp()) {
    const book = seg.book;
    book[field] = value;
    if (book.q === base.book.q && book.a === base.book.a && book.status === base.book.status) {
        seg.book = clone(base.book);
    } else if (!book.q && !book.a && base.book.status === 'none') {
        seg.book = clone(base.book);
    } else if (book.status === 'none') {
        // 資料規則不允許「沒有書稿卻有文字」。未完成的人工稿記為檢查未通過，讀者頁不會輸出。
        Object.assign(book, { status: 'ai', origin: 'manual', checks: { passed: false, issues: [UNFINISHED] } });
    } else if (book.status === 'ai') {
        book.origin = 'manual';
    } else {
        book.reviewed_at = now;
    }
}

export function startFromVerbatim(seg, base, now) {
    setBook(seg, base, 'q', seg.verbatim.q, now);
    setBook(seg, base, 'a', seg.verbatim.a, now);
}

export function approveBlock(seg) {
    if (!seg.book.q && !seg.book.a) return { stop: '這段還沒有書稿。按 B 以口語稿為底，再修改。' };
    if (!seg.book.a && seg.verbatim.a) return { stop: '書稿的回答是空的，不能通過。' };
    if (!seg.book.q && seg.verbatim.q) return { ask: '書稿的提問是空的。再按一次「通過」確定。' };
    return {};
}

export function approve(seg, { now = stamp(), played = false, heardEnd = false } = {}) {
    const { book, audio } = seg;
    if (book.checks?.issues.includes(UNFINISHED)) book.checks = null;
    book.status = 'reviewed';
    book.reviewed_at = now;
    if (played && audio.parts.length) audio.heard_at = now;
    if (heardEnd && audio.tail && !audio.tail.checked_at) audio.tail.checked_at = now;
}

// ---- 音頻 ----

export function setEdge(seg, part, edge, seconds, duration, now = stamp()) {
    const target = seg.audio.parts[part];
    if (!target || !Number.isFinite(seconds)) return '時間格式不對';
    const value = round(Math.max(0, duration ? Math.min(seconds, duration) : seconds));
    if (edge === 'start' ? value >= target.end : value <= target.start) return '起點必須早於終點';
    target[edge] = value;
    if (edge === 'end' && part === seg.audio.parts.length - 1 && seg.audio.tail) seg.audio.tail.checked_at = now;
    return '';
}

export function acceptTail(seg, now = stamp()) {
    const tail = seg.audio.tail;
    if (!tail || tail.suggested_end === null) return '這段沒有建議的結尾';
    const last = seg.audio.parts.length - 1;
    return setEdge(seg, last, 'end', tail.suggested_end, 0, now);
}

export function keepTail(seg, now = stamp()) {
    if (!seg.audio.tail) return '這段沒有結尾修剪紀錄';
    seg.audio.tail.checked_at = now;
    return '';
}

export function restoreTail(seg, now = stamp()) {
    if (!seg.audio.tail) return '這段沒有結尾修剪紀錄';
    return setEdge(seg, seg.audio.parts.length - 1, 'end', seg.audio.tail.original_end, 0, now);
}

// 與同場其他段落（含開場、收場）的重疊。只回報，不修改。
export function overlaps(seg, session) {
    const others = session.segments.filter((s) => s.id !== seg.id)
        .map((s) => ({ id: s.id, label: `第 ${s.seq} 題`, parts: s.audio.parts }));
    if (session.opening) others.push({ id: null, label: '開場', parts: session.opening.parts });
    if (session.closing) others.push({ id: null, label: '收場', parts: session.closing.parts });
    const out = [];
    seg.audio.parts.forEach((p, part) => {
        for (const other of others) {
            other.parts.forEach((o, otherPart) => {
                const seconds = round(Math.min(p.end, o.end) - Math.max(p.start, o.start));
                if (o.file !== p.file || seconds < 0.001) return;
                out.push({ part, id: other.id, label: other.label, otherPart, seconds, before: o.start < p.start, last: otherPart === other.parts.length - 1 });
            });
        }
        seg.audio.parts.slice(part + 1).forEach((o) => {
            const seconds = round(Math.min(p.end, o.end) - Math.max(p.start, o.start));
            if (o.file === p.file && seconds >= 0.001) out.push({ part, id: null, label: '本段另一個區間', seconds });
        });
    });
    return out;
}

// ---- 標籤與目錄位置 ----

export function toggleTag(seg, id) {
    seg.tags = seg.tags.includes(id) ? seg.tags.filter((t) => t !== id) : [...seg.tags, id];
}

export function replaceTag(seg, from, to) {
    seg.tags = [...new Set(seg.tags.map((t) => (t === from ? to : t)).filter(Boolean))];
}

export function place(seg, node, order) {
    seg.toc.new = node;
    seg.toc.new_order = node ? order : null;
}

// list 是節點內依序排列的 { id, order }；把 moving 移到 before 之前（null 代表最後）。
// 回傳需要改動的 id → 新順序；沒動到的段落盡量保留原順序，差異才小。
export function reorder(list, moving, before) {
    const picked = new Set(moving);
    const rest = list.filter((r) => !picked.has(r.id));
    const at = before === null ? rest.length : rest.findIndex((r) => r.id === before);
    const moved = moving.map((id) => ({ id, order: null, was: list.find((r) => r.id === id)?.order ?? null }));
    const changes = new Map();
    let last = 0;
    for (const r of [...rest.slice(0, at), ...moved, ...rest.slice(at)]) {
        const order = r.order !== null && r.order > last ? r.order : last + 1;
        if (order !== (r.was ?? r.order)) changes.set(r.id, order);
        last = order;
    }
    return changes;
}

export function formatTime(seconds) {
    const ms = Math.round(seconds * 1000);
    const text = `${two(Math.floor(ms / 60000) % 60)}:${two(Math.floor(ms / 1000) % 60)}.${String(ms % 1000).padStart(3, '0').replace(/0$/, '')}`;
    return ms >= 3600000 ? `${Math.floor(ms / 3600000)}:${text}` : text;
}

export function parseTime(text) {
    const parts = text.trim().replace(/：/g, ':').split(':');
    if (!parts.length || parts.length > 3 || parts.some((p) => !/^\d+(\.\d+)?$/.test(p))) return NaN;
    return round(parts.reduce((sum, p) => sum * 60 + Number(p), 0));
}
