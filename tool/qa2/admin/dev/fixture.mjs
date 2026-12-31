// 測試用的虛構資料：3 場、36 段，涵蓋各種狀態。不含任何真實提問。
import { readFileSync } from 'node:fs';
import { dumps } from '../shared/canonical.js';

const schema = (name) => JSON.parse(readFileSync(new URL(`../shared/${name}.schema.json`, import.meta.url), 'utf8'));
export const schemas = { segment: schema('segments'), toc: schema('toc'), tag: schema('tags') };
export const write = (kind, doc) => dumps(doc, schemas[kind]);

export const EVIL = '<script>window.hacked=1</script><img src=x onerror="window.hacked=1">';
export const SECONDS = 60;
export const segmentId = (n) => 'question-' + String(n).padStart(12, '0');
export const pathOf = (session) => `qa2_data/segments/${session}.json`;
export const TOC = 'qa2_data/toc/new.json';
export const TAGS = 'qa2_data/tags.json';
export const SESSIONS = ['2025-01-01-main', '2025-01-02-wechat', '2025-01-03-tieba'];

function segment(n, seq, session, file, start) {
    return {
        id: segmentId(n), n, seq, asker: { name: `测试者${n}`, anonymous: false },
        asked_on: session.slice(0, 10), asked_time: null, answered_on: session.slice(0, 10),
        verbatim: { q: `第${n}个问题，这里怎么办？`, a: `测试者${n}，这个这个第${n}个回答，就是说没有问题的。\n然后继续坐下去。` },
        book: { q: '', a: '', status: 'none', origin: null, model: null, rules_version: null, reviewed_at: null, checks: null },
        publish: { in_book: true, suggest_exclude: null },
        toc: { new: null, new_order: null, legacy: null, legacy_order: null },
        tags: [], audio: { none: false, parts: [{ file, start, end: start + 4 }], tail: null, heard_at: null },
        images: [], flags: [], trad_overrides: [],
    };
}

const draft = (seg, passed = true, issues = []) => Object.assign(seg.book, {
    q: seg.verbatim.q, a: seg.verbatim.a.replace('这个这个', '').replace('就是说', ''),
    status: 'ai', origin: 'ai', model: 'test', rules_version: '1.0', checks: { passed, issues },
});

export function fixture() {
    const files = new Map([['index.html', '<!doctype html>\n']]);
    let n = 0;
    for (const id of SESSIONS) {
        const names = id.endsWith('wechat') ? [`${id}（上）.opus`, `${id}（下）.opus`] : [`${id}.opus`];
        const segments = Array.from({ length: 12 }, (_, i) => segment(++n, i + 1, id, names[0], 1 + i * 4));
        if (names.length === 2) {
            segments[11].audio.parts = [{ file: names[0], start: 45, end: 47 }, { file: names[1], start: 0, end: 1 }];
        }
        files.set(pathOf(id), write('segment', {
            session_id: id, date: id.slice(0, 10), source: id.split('-')[3], audio_files: names.map((file) => ({ file, duration: SECONDS })),
            opening: { text: '开场', parts: [{ file: names[0], start: 0, end: 1 }] }, closing: null, segments,
        }));
    }
    const change = (session, fn) => {
        const doc = JSON.parse(files.get(pathOf(session)));
        fn(doc.segments);
        files.set(pathOf(session), write('segment', doc));
    };
    change(SESSIONS[0], (s) => {
        s.forEach((seg) => draft(seg));
        s[1].verbatim.q = s[1].book.q = EVIL + '怎么办？';
        s[1].asker.name = EVIL;
        s[2].audio.tail = { original_end: 13, tier: 'R', suggested_end: 11.5, checked_at: null };
        s[3].toc = { new: 't-xiaoye-01', new_order: 1, legacy: null, legacy_order: null };
        s[4].toc = { new: 't-xiaoye-01', new_order: 2, legacy: null, legacy_order: null };
        s[5].toc = { new: 't-xiaoye-02', new_order: 1, legacy: null, legacy_order: null };
    });
    change(SESSIONS[1], (s) => {
        draft(s[0], false, ['數字不一致']);
        s[1].flags = ['privacy'];
        s[2].publish.suggest_exclude = '內容殘缺';
        s[3].book = { ...draft(s[3]), status: 'reviewed', origin: 'template', checks: null };
        s[4].audio = { none: true, parts: [], tail: null, heard_at: null };
    });
    const node = (id, title, parent, order) => ({ id, title, parent, order });
    files.set(TOC, write('toc', {
        name: 'new',
        nodes: [
            node('t-yili', '义理', null, 1), node('t-xiuxin', '修心', null, 2), node('t-xiaoye', '消业', null, 3), node('t-shenghuo', '生活', null, 4),
            node('t-qita', '其他', null, 5), node('t-xiaoye-01', '疾病', 't-xiaoye', 1), node('t-xiaoye-02', '冤亲债主', 't-xiaoye', 2), node('t-xiuxin-01', '双盘', 't-xiuxin', 1),
        ],
    }));
    return files;
}

// 直接改某一段，回傳整個檔案的文字。
export function edited(text, id, fn) {
    const doc = JSON.parse(text);
    fn(doc.segments.find((s) => s.id === id));
    return write('segment', doc);
}
