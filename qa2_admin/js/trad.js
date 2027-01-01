// 繁體預覽。發布時用的是 Python 版規則，這裡只求接近，畫面一律標示為預覽。

export class Trad {
    constructor({ chars, words, rules }) {
        this.chars = new Map(Object.entries(chars));
        this.words = new Map(Object.entries(words));
        this.rules = rules.map(([pattern, right]) => [new RegExp(pattern, 'gu'), right]);
        this.starts = new Map();        // 首字 → 詞長，長的在前
        for (const word of this.words.keys()) {
            const sizes = this.starts.get(word[0]) || this.starts.set(word[0], new Set()).get(word[0]);
            sizes.add(word.length);
        }
        for (const [k, v] of this.starts) this.starts.set(k, [...v].sort((a, b) => b - a));
    }

    convert(text) {
        let out = '';
        for (let i = 0; i < text.length;) {
            const size = (this.starts.get(text[i]) || []).find((n) => this.words.has(text.slice(i, i + n)));
            if (size) {
                out += this.words.get(text.slice(i, i + size));
                i += size;
            } else {
                const c = String.fromCodePoint(text.codePointAt(i));
                out += this.chars.get(c) ?? c;
                i += c.length;
            }
        }
        for (const [pattern, right] of this.rules) out = out.replace(pattern, right);
        return out;
    }

    // 搜尋與選單比對用：簡繁都轉成同一種寫法。
    fold(text) {
        return Array.from(text, (c) => this.chars.get(c) ?? c).join('');
    }
}

// 與 tool/qa2/site/model.py 的 apply_overrides 相同：前後文必須剛好出現一次。
export function applyOverrides(text, field, overrides) {
    const lost = [];
    for (const o of overrides) {
        if (o.field !== field) continue;
        const from = o.before + o.auto + o.after;
        if (from && text.split(from).length === 2) text = text.replace(from, () => o.before + o.fixed + o.after);
        else lost.push(o);
    }
    return { text, lost };
}

// 選取的文字 → 例外。前後文逐步加長到全文只出現一次為止。
export function makeOverride(text, field, start, end, fixed) {
    const auto = text.slice(start, end);
    for (let size = 4; size <= 40; size += 4) {
        const before = text.slice(Math.max(0, start - size), start);
        const after = text.slice(end, end + size);
        if (text.split(before + auto + after).length === 2) return { field, auto, fixed, before, after };
    }
    return null;
}
