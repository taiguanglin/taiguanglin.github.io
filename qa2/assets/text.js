// 搜尋用的文字處理（tool/qa2/site/qtext.py 的 JavaScript 版，規則說明見該檔）。
// 兩邊讀同一份對照表；改規則時兩個檔案與共用測試案例要一起改。

const DIGITS = '0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ-_';
const VALUE = new Map(Array.from(DIGITS, (c, i) => [c, i]));
const SHARDS = 256;

export class Tables {
    constructor(fold, pinyin) {
        this.map = new Map();
        for (const row of fold.rows) {
            const [target, ...sources] = Array.from(row);
            for (const c of sources) this.map.set(c, target);
        }
        this.keep = fold.keep;
        this.syllable = new Map();
        for (const [sound, chars] of pinyin.rows) for (const c of chars) this.syllable.set(c, sound);
    }

    // chars 與 at 等長；at 是每個字在原文的 UTF-16 位置，另附原文該字的長度。
    fold(text) {
        const chars = [], at = [], size = [];
        let i = 0;
        for (const raw of text) {
            const c = this.map.get(raw) || raw;
            const code = c.codePointAt(0);
            if (this.keep.some(([lo, hi]) => lo <= code && code <= hi)) {
                chars.push(c);
                at.push(i);
                size.push(raw.length);
            }
            i += raw.length;
        }
        return { chars, at, size };
    }

    sounds(chars) {
        return chars.map((c) => this.syllable.get(c) || c);
    }
}

export function pairs(chars) {
    return chars.slice(1).map((c, i) => chars[i] + c);
}

export function soundPairs(sounds) {
    return sounds.slice(1).map((s, i) => sounds[i] + "'" + s);
}

export function shard(term) {
    let h = 2166136261;
    for (const c of term) h = Math.imul(h ^ c.codePointAt(0), 16777619) >>> 0;
    return ((h ^ (h >>> 16)) >>> 0 & (SHARDS - 1)).toString(16).padStart(2, '0');
}

export function unpack(text) {
    const out = [];
    let last = 0, acc = 0;
    for (const c of text) {
        const v = VALUE.get(c);
        acc = acc * 32 + (v & 31);
        if (v >= 32) {
            last += acc;
            out.push(last);
            acc = 0;
        }
    }
    return out;
}

// 套用 indexer.py diff() 的結果，由本頁語言的統一字形推回另一種語言的。
export function patch(chars, edits) {
    const out = chars.slice();
    for (const [at, cut, add] of edits.slice().reverse()) out.splice(at, cut, ...Array.from(add));
    return out;
}
