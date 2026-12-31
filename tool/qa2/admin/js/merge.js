// 以段落（或目錄節點、標籤）為單位的三方合併。null 代表「沒有這一筆」。
import { clone, same } from './model.js';

export function verdict(base, mine, theirs) {
    if (same(mine, theirs)) return 'same';
    if (same(base, theirs)) return 'mine';
    if (same(base, mine)) return 'theirs';
    return 'conflict';
}

// 狀態、時間與文字互相牽連，所以 book 與 audio 各自視為不可再分的一塊。
const UNITS = {
    segment: [
        ['asker', '提問者'], ['asked_on', '提問日期'], ['verbatim', '口語稿'], ['book', '書稿'],
        ['publish', '收入書稿'], ['toc', '目錄位置'], ['tags', '標籤'], ['audio', '音頻起訖'],
        ['images', '插圖'], ['flags', '標記'], ['trad_overrides', '繁體例外'],
    ],
    toc: [['title', '標題'], ['parent', '上層'], ['order', '順序']],
    tag: [['name', '名稱'], ['group', '分組'], ['definition', '定義'], ['synonyms', '同義詞']],
};

export function changedUnits(kind, a, b) {
    if (!a || !b) return [];
    return UNITS[kind].filter(([key]) => !same(a[key], b[key])).map(([key, label]) => ({ key, label }));
}

// 兩邊改的欄位沒有重複時，回傳合併結果；有重複就回傳 null。
export function combine(kind, base, mine, theirs) {
    if (!base || !mine || !theirs) return null;
    const ours = changedUnits(kind, base, mine).map((u) => u.key);
    const others = changedUnits(kind, base, theirs).map((u) => u.key);
    if (ours.some((key) => others.includes(key))) return null;
    const out = clone(theirs);
    ours.forEach((key) => { out[key] = clone(mine[key]); });
    return out;
}

export function readItem(kind, doc, id) {
    const list = kind === 'segment' ? doc.segments : kind === 'toc' ? doc.nodes : doc.tags;
    return list.find((x) => x.id === id) ?? null;
}

export function writeItem(kind, doc, id, value) {
    const list = kind === 'segment' ? doc.segments : kind === 'toc' ? doc.nodes : doc.tags;
    const at = list.findIndex((x) => x.id === id);
    if (value === null) {
        if (at >= 0) list.splice(at, 1);
    } else if (at >= 0) {
        list[at] = clone(value);
    } else if (kind === 'tag') {
        // 檔案順序就是顯示順序，新標籤接在同組最後。
        const last = list.findLastIndex((t) => t.group === value.group);
        list.splice(last < 0 ? list.length : last + 1, 0, clone(value));
    } else {
        list.push(clone(value));
    }
}
