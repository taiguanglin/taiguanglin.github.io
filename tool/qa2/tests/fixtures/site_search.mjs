// 以瀏覽器用的同一份程式在 node 執行。標準輸入為工作內容，結果寫到標準輸出。
//   { site, jobs: [{ lang, q, only? }] }   搜尋；每題都當成第一次搜尋，計算下載量
//   { site, text: { fold, pinyin, cases } } 文字處理，與 qtext.py 對照
import { readFileSync } from 'node:fs';
import { gzipSync } from 'node:zlib';
import { pathToFileURL } from 'node:url';

const { assets, site, jobs, text } = JSON.parse(readFileSync(0, 'utf8'));
const code = (name) => import(pathToFileURL(`${assets}/${name}`).href);

if (text) {
    const t = await code('text.js');
    const tables = new t.Tables(text.fold, text.pinyin);
    console.log(JSON.stringify(text.cases.map((c) => {
        const f = tables.fold(c);
        const terms = [...t.pairs(f.chars), ...t.soundPairs(tables.sounds(f.chars))];
        return { fold: f.chars.join(''), back: f.at.map((i, k) => c.slice(i, i + f.size[k])), terms, shards: terms.map(t.shard) };
    })));
} else {
    const { Engine } = await code('search.js');
    const files = new Map();
    const synonyms = JSON.parse(readFileSync(`${site}/data/synonyms.json`, 'utf8'));
    const fetchFile = (path) => {
        if (!files.has(path)) {
            const raw = readFileSync(`${site}/${path}`);
            files.set(path, [raw.toString(), gzipSync(raw).length]);
        }
        return files.get(path);
    };
    const out = [];
    for (const { lang, q, only } of jobs) {
        const bytes = { index: 0, text: 0, files: 0 };
        const read = async (path) => {
            const [body, size] = fetchFile(path);
            bytes[/^data\/[st]\//.test(path) ? 'text' : 'index'] += size;
            bytes.files++;
            return body;
        };
        const from = performance.now();
        const r = await new Engine({ read, lang, synonyms }).search(q, only ? (n) => only.includes(n) : undefined);
        out.push({ total: r.total, hint: r.suggestion(), bytes, ms: Math.round(performance.now() - from), more: !r.done,
                   found: r.found.map((x) => ({ id: x.rec.id, tier: x.tier, score: x.score, words: x.words,
                                                marked: x.spans.map((s) => x.rec.text[s.field].slice(s.from, s.to)) })) });
    }
    console.log(JSON.stringify(out));
}
