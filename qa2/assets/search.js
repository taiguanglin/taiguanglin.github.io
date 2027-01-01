// 搜尋核心。不碰 DOM，瀏覽器與 node（測試）用同一份。
//
// 兩步：先用索引挑出候選段落，再讀候選的全文確認是否真的相符並排序。
// 每次查詢讀取的索引片數有上限（首次下載 300 KB 以內），所以長句只抽查部分相鄰兩字。
import { Tables, pairs, soundPairs, shard, unpack } from './text.js?v=ffcffb6d4f';

export const TIER = { exact: 4, all: 3, sound: 2, near: 1 };
const LIMIT = { phrases: 5, chars: 60, g: 6, p: 4, u: 3 };
const ENOUGH = 10;          // 完全相符的段落少於這個數目時，才再找相近的
const FIRST = 40, NEXT = 20;
const LEVEL = [1, 0.96, 0.92];
const CHUNK = 8;

const memo = (load) => {
    const seen = new Map();
    return (key) => {
        if (!seen.has(key)) {
            const job = load(key);
            seen.set(key, job);
            job.catch(() => seen.delete(key));
        }
        return seen.get(key);
    };
};

export class Engine {
    // read(path) → Promise<string>；lang：s | t；synonyms：[[詞, …], …]；total：全部段數
    // prefer：兩種文字都相符時節錄哪一種（book | verbatim）
    constructor({ read, lang, synonyms = [], total = 9300, prefer = 'book' }) {
        this.order = prefer === 'book' ? [2, 3, 0, 1] : [0, 1, 2, 3];
        this.read = read;
        this.lang = lang;
        this.synonyms = synonyms;
        this.total = total;
        this.tables = memo(async () => {
            const [fold, pinyin] = await Promise.all(['data/fold.json', 'data/pinyin.json'].map(read));
            return new Tables(JSON.parse(fold), JSON.parse(pinyin));
        });
        this.common = memo(async () => new Set((await read('data/idx/common.txt')).trim().match(/../gu) || []));
        this.shard = memo(async (path) => {
            const rows = new Map();
            for (const line of (await read(path)).split('\n')) {
                const tab = line.indexOf('\t');
                if (tab > 0) rows.set(line.slice(0, tab), line.slice(tab + 1));
            }
            return rows;
        });
        this.chunk = memo(async (k) => new Map(JSON.parse(await read(`data/${lang}/${k}.json`)).map((r) => [r.n, r])));
    }

    async record(n) {
        return (await this.chunk(Math.floor(n / CHUNK))).get(n);
    }

    // allow(n)：篩選條件；回傳的 more() 取下一批
    async search(text, allow = () => true) {
        const tables = await this.tables();
        const phrases = parse(text, tables, this.synonyms);
        if (!phrases.length) return new Results(this, tables, [], []);
        const common = await this.common();
        const budget = { g: LIMIT.g, p: LIMIT.p, u: LIMIT.u };

        await this.lookup('g', phrases.filter((p) => p.chars.length > 1), budget, common);
        await this.lookup('u', phrases.filter((p) => p.chars.length === 1), budget, common);
        const exact = new Results(this, tables, phrases, this.gather(phrases, allow).filter((h) => h.whole));
        await exact.more(FIRST, true);
        if (exact.found.filter((r) => r.tier >= TIER.all).length >= ENOUGH) return exact;

        // 完全相符的不夠：加入同音與部分相符
        await this.lookup('p', phrases.filter((p) => p.chars.length > 1), budget, common);
        exact.hits = this.gather(phrases, allow).filter((h) => h.score >= 0.3);
        await exact.more(FIRST, true);
        return exact;
    }

    // 為各詞挑選要查的位置，直到片數用完；同一片裡的其他位置一併使用
    async lookup(kind, phrases, budget, common) {
        const chosen = new Set();
        const terms = phrases.map((p) => p.terms[kind]);
        const queues = phrases.map((p, i) => order(p, kind, common).map((at) => terms[i][at]));
        for (let i = 0; queues.some((q) => i < q.length); i++) {
            for (const q of queues) {
                if (i >= q.length) continue;
                const s = shard(q[i]);
                if (chosen.has(s) || chosen.size < budget[kind]) chosen.add(s);
            }
        }
        const loaded = new Map(await Promise.all([...chosen].map(async (s) => [s, await this.shard(`data/idx/${kind}/${s}.txt`)])));
        phrases.forEach((p, i) => terms[i].forEach((term, at) => {
            const rows = loaded.get(shard(term));
            if (!rows) return;
            const lists = rows.has(term) ? rows.get(term).split(';').map(unpack) : [];
            const count = lists.reduce((sum, l) => sum + l.length, 0);
            p.found[kind].set(at, { lists, weight: Math.log(1 + this.total / (count + 1)) });
        }));
    }

    // 各詞命中的比例；whole 表示查過的位置全部命中。同義詞與原詞取較高者。
    gather(phrases, allow) {
        const all = new Map();
        phrases.forEach((p) => {
            const scores = new Map(), certain = p.found.g.size + p.found.u.size;
            let sum = 0;
            const spots = new Set([...p.found.g.keys(), ...p.found.p.keys(), ...p.found.u.keys()]);
            for (const at of spots) {
                const exact = p.found.g.get(at) || p.found.u.get(at), sound = p.found.p.get(at);
                const weight = (exact || sound).weight;
                sum += weight;
                const best = new Map();
                sound?.lists.forEach((l) => l.forEach((n) => best.set(n, 0.8)));
                exact?.lists.forEach((l, k) => l.forEach((n) => best.set(n, LEVEL[k])));
                for (const [n, v] of best) {
                    const row = scores.get(n) || [0, 0];
                    row[0] += v * weight;
                    row[1] += v > 0.8 ? 1 : 0;
                    scores.set(n, row);
                }
            }
            for (const [n, [score, exact]] of scores) {
                if (!allow(n)) continue;
                if (!all.has(n)) all.set(n, new Map());
                const row = all.get(n), old = row.get(p.slot);
                const now = { score: score / sum, whole: exact === certain };
                if (!old || now.score > old.score) row.set(p.slot, now);
            }
        });
        const slots = new Set(phrases.map((p) => p.slot)).size;
        const out = [];
        for (const [n, row] of all) {
            const got = [...row.values()];
            out.push({ n, score: got.reduce((s, x) => s + x.score, 0) / slots, whole: got.length === slots && got.every((x) => x.whole) });
        }
        return out.sort((a, b) => b.whole - a.whole || b.score - a.score || b.n - a.n);
    }
}

function parse(text, tables, synonyms) {
    const slots = [];
    for (const part of text.normalize('NFC').split(/\s+/)) {
        const chars = tables.fold(part).chars.slice(0, LIMIT.chars);
        if (chars.length && !slots.some((p) => p.chars.join('') === chars.join(''))) slots.push(phrase(chars, slots.length, tables));
    }
    slots.length = Math.min(slots.length, LIMIT.phrases);
    const out = [...slots];
    for (const p of slots) {
        const key = p.chars.join('');
        const group = synonyms.map((g) => g.map((w) => tables.fold(w).chars)).find((g) => g.some((w) => w.join('') === key));
        for (const chars of (group || []).slice(0, 4)) {
            if (chars.length > 1 && chars.join('') !== key) out.push({ ...phrase(chars, p.slot, tables), synonym: true });
        }
    }
    return out;
}

function phrase(chars, slot, tables) {
    const sounds = tables.sounds(chars);
    return { chars, sounds, slot, terms: { g: pairs(chars), p: soundPairs(sounds), u: chars },
             found: { g: new Map(), p: new Map(), u: new Map() } };
}

// 常見的組合分辨不出段落，排到最後；其餘由頭尾往中間取，分散在整句
function order(p, kind, common) {
    const rank = (i) => {
        const plain = kind !== 'u' && common.has(p.terms.g[i]) ? 1 : 0;
        // 同音：優先查索引中沒有（或很少見）的組合，錯字多半在那裡
        const rare = kind === 'p' && p.found.g.has(i) ? -p.found.g.get(i).weight : 0;
        return [plain, rare];
    };
    return spread(p.terms[kind].length).map((i) => [i, ...rank(i)])
        .sort((a, b) => a[1] - b[1] || a[2] - b[2]).map(([i]) => i);
}

// 0…size-1 依「頭、尾、中間、四分之一……」排列
function spread(size) {
    const out = [0, size - 1], gaps = [[0, size - 1]];
    while (gaps.length) {
        const [a, b] = gaps.shift(), mid = (a + b) >> 1;
        if (mid === a) continue;
        out.push(mid);
        gaps.push([a, mid], [mid, b]);
    }
    return [...new Set(out)];
}

export class Results {
    constructor(engine, tables, phrases, hits) {
        Object.assign(this, { engine, tables, phrases, hits, found: [], seen: new Set() });
    }

    get done() {
        return !this.hits.some((h) => !this.seen.has(h.n));
    }

    // 尚未讀全文確認時，只能說「約」
    get total() {
        const waiting = this.hits.filter((h) => h.whole && !this.seen.has(h.n)).length;
        return waiting + this.found.filter((r) => r.tier >= TIER.all).length;
    }

    // resort：與已有的結果一起重排；之後的批次接在後面，不動已顯示的順序
    async more(count = NEXT, resort = false) {
        const batch = this.hits.filter((h) => !this.seen.has(h.n)).slice(0, count);
        batch.forEach((h) => this.seen.add(h.n));
        const rows = await Promise.all(batch.map((h) => this.engine.record(h.n)));
        const fresh = rows.map((r) => r && judge(r, this.phrases, this.tables, this.engine.order)).filter(Boolean);
        const sort = (a, b) => b.tier - a.tier || b.score - a.score || b.rec.n - a.rec.n;
        if (resort) this.found = [...this.found, ...fresh].sort(sort);
        else this.found.push(...fresh.sort(sort));
        return fresh;
    }

    // 相近結果實際寫法中最常見的一種，用原文的字形
    suggestion() {
        if (this.found.filter((r) => r.tier >= TIER.all).length >= 3) return null;
        const votes = new Map();
        this.found.slice(0, 20).forEach((r, i) => {
            if (r.tier >= TIER.all || !r.words) return;
            votes.set(r.words, (votes.get(r.words) || 0) + 1 / (1 + i / 5));
        });
        const best = [...votes].sort((a, b) => b[1] - a[1])[0];
        return best ? best[0] : null;
    }
}

// 讀全文確認。回傳 null 表示不夠相近，不列入結果。
function judge(rec, phrases, tables, order) {
    const fields = rec.text.map((t, i) => {
        const own = tables.fold(t);
        const versions = [own];
        if (rec.alt?.[i]) versions.push(splice(own, rec.alt[i]));
        return versions;
    });
    const slots = new Map();
    for (const p of phrases) {
        const best = match(p, fields, tables, order.filter((i) => i < fields.length));
        const old = slots.get(p.slot);
        if (best && (!old || best.quality > old.quality)) slots.set(p.slot, best);
    }
    const slotCount = new Set(phrases.map((p) => p.slot)).size;
    const got = [...slots.values()];
    if (!got.length || got.length < slotCount && got.reduce((s, m) => s + m.quality, 0) / slotCount < 0.6) return null;

    let tier = got.length < slotCount ? TIER.near : Math.min(...got.map((m) => m.tier));
    if (slotCount > 1 && tier === TIER.exact) tier = joined(phrases, fields) ? TIER.exact : TIER.all;
    const field = got.reduce((a, b) => (b.quality > a.quality ? b : a)).field;
    const spans = got.flatMap((m) => m.spans.filter((s) => s.field === field));
    const quality = got.reduce((s, m) => s + m.quality, 0) / slotCount;
    const often = got.reduce((s, m) => s + Math.min(m.times, 8), 0) / slotCount;
    const words = got.length === slotCount && got.every((m) => m.word)
        ? [...slots].sort((a, b) => a[0] - b[0]).map(([, m]) => m.word.map(([f, a, b]) => rec.text[f].slice(a, b)).join('')).join(' ') : null;
    return { rec, tier, field, spans, words, synonym: got.some((m) => m.synonym),
             score: quality + 0.004 * often + (got.some((m) => m.asked) ? 0.03 : 0) };
}

function joined(phrases, fields) {
    const all = phrases.filter((p) => !p.synonym).map((p) => p.chars.join('')).join('');
    return fields.some((v) => v.some((f) => f.chars.join('').includes(all)));
}

function match(p, fields, tables, order) {
    const size = p.chars.length;
    let best = null;
    const spans = [];
    let times = 0, asked = false;
    order.forEach((field) => {
        for (const f of fields[field]) {
            const at = positions(f.chars, p.chars);
            if (!at.length) continue;
            spans.push(...at.map((i) => span(f, field, i, i + size)));
            times += at.length;
            asked ||= field % 2 === 0;
            break;
        }
    });
    if (spans.length) {
        return { tier: p.synonym ? TIER.all : TIER.exact, quality: p.synonym ? 0.97 : 1, times, asked, spans,
                 field: spans[0].field, word: [[spans[0].field, spans[0].from, spans[0].to]], synonym: p.synonym };
    }
    if (p.synonym || size < 2) return null;

    order.forEach((field) => {
        for (const f of fields[field]) {
            const sounds = tables.sounds(f.chars);
            const same = positions(sounds, p.sounds);
            let now = null;
            if (same.length) {
                now = { tier: TIER.sound, quality: 0.9, times: same.length, spans: same.map((i) => span(f, field, i, i + size)) };
            } else if (size >= 4) {
                const near = closest(p, f.chars, sounds);
                if (near.quality >= (size < 6 ? 0.75 : size < 9 ? 0.65 : 0.6)) {
                    now = { tier: TIER.near, quality: near.quality * 0.9, times: 1, spans: [span(f, field, near.from, near.to)] };
                }
            }
            if (now && (!best || now.quality > best.quality)) {
                best = { ...now, field, asked: field % 2 === 0, word: [[field, now.spans[0].from, now.spans[0].to]] };
            }
        }
    });
    return best || scattered(p, fields, order);
}

// 句子沒有連續出現，但大部分的字詞都在同一段裡
function scattered(p, fields, order) {
    if (p.chars.length < 4) return null;
    const text = fields.map((v) => v.map((f) => f.chars.join('')).join('\n'));
    const usual = [...p.found.g.values()].map((x) => x.weight).sort((a, b) => a - b);
    const middle = usual[usual.length >> 1] || 1;
    let sum = 0, got = 0;
    const present = [];
    p.terms.g.forEach((term, i) => {
        const weight = p.found.g.get(i)?.weight ?? middle;
        sum += weight;
        const field = order.find((i) => text[i].includes(term));
        if (field === undefined) return;
        got += weight;
        present.push([field, i]);
    });
    if (got / sum < 0.6) return null;
    const count = [0, 0, 0, 0];
    present.forEach(([f]) => { count[f]++; });
    const field = order.reduce((a, b) => (count[b] > count[a] ? b : a));
    const f = fields[field][0], spans = [];
    present.forEach(([where, i]) => {
        if (where !== field) return;
        const at = positions(f.chars, [p.chars[i], p.chars[i + 1]])[0];
        if (at !== undefined) spans.push(span(f, field, at, at + 2));
    });
    return { tier: TIER.near, quality: 0.6 * got / sum, times: 1, field, asked: field % 2 === 0, spans, word: null };
}

function positions(chars, want) {
    const out = [];
    for (let i = 0; i + want.length <= chars.length; i++) {
        let k = 0;
        while (k < want.length && chars[i + k] === want[k]) k++;
        if (k === want.length) { out.push(i); i += k - 1; }
    }
    return out;
}

function span(f, field, from, to) {
    return { field, from: f.at[from], to: f.at[to - 1] + f.size[to - 1] };
}

// 全文中與查詢最接近的一段（可錯字、漏字、多字；同音的錯字扣得少）
function closest(p, chars, sounds) {
    const m = p.chars.length;
    let cost = Array.from({ length: m + 1 }, (_, i) => i), start = new Array(m + 1).fill(0);
    let best = { cost: m, from: 0, to: 1 };
    for (let j = 1; j <= chars.length; j++) {
        const c = [0], s = [j - 1];
        for (let i = 1; i <= m; i++) {
            const swap = p.chars[i - 1] === chars[j - 1] ? 0 : p.sounds[i - 1] === sounds[j - 1] ? 0.4 : 1;
            c[i] = cost[i - 1] + swap;
            s[i] = i === 1 ? j - 1 : start[i - 1];
            if (cost[i] + 1 < c[i]) { c[i] = cost[i] + 1; s[i] = start[i]; }
            if (c[i - 1] + 1 < c[i]) { c[i] = c[i - 1] + 1; s[i] = s[i - 1]; }
        }
        if (c[m] < best.cost) best = { cost: c[m], from: s[m], to: j };
        cost = c;
        start = s;
    }
    return { quality: 1 - best.cost / m, from: best.from, to: best.to };
}

// 另一種語言的統一字形，位置仍指向本頁的原文
function splice(f, edits) {
    const chars = f.chars.slice(), at = f.at.slice(), size = f.size.slice();
    for (const [i, cut, add] of edits.slice().reverse()) {
        const fresh = Array.from(add);
        const from = fresh.map((_, k) => Math.min(i + Math.min(k, Math.max(cut, 1) - 1), f.at.length - 1));
        chars.splice(i, cut, ...fresh);
        at.splice(i, cut, ...from.map((x) => f.at[x]));
        size.splice(i, cut, ...from.map((x) => f.size[x]));
    }
    return { chars, at, size };
}
