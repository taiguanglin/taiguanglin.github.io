// 把草稿合併到最新的 main，合成一次提交。草稿格式見 drafts.js。
import { clone, spreadOrders, checkToc } from './model.js';
import { combine, readItem, verdict, writeItem } from './merge.js';
import { checkSegment, validate } from './validate.js';

const RETRIES = 6;
const RELOAD = '修改仍在這台裝置。請按「重試」讀取最新內容，再依提示調整。';

export class Cancelled extends Error {}

export function describe(drafts) {
    const count = (kind) => drafts.filter((d) => d.kind === kind).length;
    const parts = [['segment', '校對', '段'], ['toc', '目錄', '項'], ['tag', '標籤', '項']]
        .filter(([kind]) => count(kind)).map(([kind, verb, unit]) => `${verb} ${count(kind)} ${unit}`);
    return 'qa2：' + parts.join('、');
}

/**
 * github    GitHub 物件
 * folder    資料目錄
 * readFile  (path, sha) → 文字
 * drafts    這次要存的草稿（快照，不會被修改）
 * dumps     (kind, doc) → 固定序列化文字
 * schemas   { segment, toc, tag }
 * ask       ([{ draft, theirs, combined, missing }]) → 每筆 'mine' | 'theirs' | 'both' | 'later'；取消則回傳 null
 * usage     (listing, docs) → { nodes:Set, tags:Set }，全部段落（套用 docs 後）用到的目錄與標籤
 *
 * 回傳 { head, listing, files, saved, dropped, later, problems }。saved 的每筆是 { draft, value }。
 */
export async function saveDrafts({ github, folder, readFile, drafts, dumps, schemas, ask, usage }) {
    let work = drafts.map((d) => ({ ...d }));
    const dropped = [];
    const later = [];
    const problems = [];

    for (let attempt = 0; ; attempt++) {
        const head = await github.head();
        const listing = await github.list(head, folder);
        const docs = new Map();
        const conflicts = [];
        const saved = [];
        const written = [];

        for (const draft of work) {
            if (!docs.has(draft.path)) {
                const text = listing.has(draft.path) ? await readFile(draft.path, listing.get(draft.path)) : null;
                if (text === null && draft.kind !== 'tag') throw new Error(`main 上找不到 ${draft.path}`);
                docs.set(draft.path, { kind: draft.kind, before: text, doc: text === null ? { tags: [] } : JSON.parse(text) });
            }
            const { doc } = docs.get(draft.path);
            const theirs = readItem(draft.kind, doc, draft.id);
            const result = verdict(draft.base, draft.mine, theirs);
            if (result === 'conflict' || (result === 'mine' && theirs === null && draft.kind === 'segment')) {
                conflicts.push({
                    draft, theirs: clone(theirs), missing: theirs === null && draft.kind === 'segment',
                    combined: combine(draft.kind, draft.base, draft.mine, theirs),
                });
            } else {
                saved.push({ draft, value: clone(result === 'mine' ? draft.mine : theirs) });
                if (result === 'mine') written.push(draft);
            }
        }

        if (conflicts.length) {
            const answers = await ask(conflicts);
            if (!answers) throw new Cancelled('已取消，修改仍保存在這台裝置。');
            conflicts.forEach(({ draft, theirs, combined }, i) => {
                const answer = answers[i];
                if (answer === 'mine') draft.base = theirs;
                else if (answer === 'both' && combined) Object.assign(draft, { base: theirs, mine: combined });
                else {
                    work = work.filter((d) => d !== draft);
                    (answer === 'theirs' ? dropped : later).push(draft);
                }
            });
            continue;       // 使用者思考期間 main 可能又變了，重讀一次
        }

        for (const draft of written) {
            const { doc } = docs.get(draft.path);
            const errors = draft.kind === 'segment' ? checkSegment(draft.mine, doc, schemas.segment) : [];
            if (errors.length) {
                problems.push({ draft, errors });
                saved.splice(saved.findIndex((s) => s.draft === draft), 1);
            } else {
                writeItem(draft.kind, doc, draft.id, draft.mine);
            }
        }
        const bad = new Set(problems.map((p) => p.draft));
        work = work.filter((d) => !bad.has(d));

        await checkLinks({ docs, written: written.filter((d) => !bad.has(d)), listing, readFile, folder, schemas, usage });

        const files = new Map();
        for (const [path, { kind, before, doc }] of docs) {
            if (!written.some((d) => d.path === path && !bad.has(d))) continue;
            const text = dumps(kind, doc);
            if (text !== before) files.set(path, text);
        }
        const done = { listing, saved, dropped, later, problems };
        if (!files.size) return { ...done, head, files };
        try {
            const next = await github.commit(head, files, describe(written.filter((d) => !bad.has(d))));
            return { ...done, head: next, files };
        } catch (error) {
            if (error.kind !== 'conflict' || attempt >= RETRIES) throw error;
            await new Promise((resolve) => setTimeout(resolve, 200 * (attempt + 1)));
        }
    }
}

// 目錄、標籤與段落互相參照，合併後可能指到剛被另一邊刪掉的項目。
async function checkLinks({ docs, written, listing, readFile, folder, schemas, usage }) {
    const load = async (path, key) => {
        if (docs.has(path)) return docs.get(path).doc[key];
        return listing.has(path) ? JSON.parse(await readFile(path, listing.get(path)))[key] : [];
    };
    const tocDoc = docs.get(folder + 'toc/new.json')?.doc;
    if (tocDoc) {
        spreadOrders(tocDoc.nodes);
        const errors = [...validate(tocDoc, schemas.toc), ...checkToc(tocDoc.nodes)];
        if (errors.length) throw new Error('目錄有問題，沒有儲存：' + errors.slice(0, 3).join('；') + '。' + RELOAD);
    }
    const tagDoc = docs.get(folder + 'tags.json')?.doc;
    if (tagDoc) {
        const errors = validate(tagDoc, schemas.tag);
        if (errors.length) throw new Error('標籤有問題，沒有儲存：' + errors.slice(0, 3).join('；'));
    }

    const nodes = new Set((await load(folder + 'toc/new.json', 'nodes')).map((n) => n.id));
    const tags = new Set((await load(folder + 'tags.json', 'tags')).map((t) => t.id));
    const gone = (kind) => written.filter((d) => d.kind === kind && d.mine === null).map((d) => d.id);
    const lost = [];
    for (const { kind, mine, base } of written) {
        if (kind !== 'segment') continue;
        if (mine.toc.new && !nodes.has(mine.toc.new)) lost.push(`${mine.id} 的目錄節點`);
        for (const t of mine.tags) if (!tags.has(t) && !base?.tags.includes(t)) lost.push(`${mine.id} 的標籤`);
    }
    if (gone('toc').length || gone('tag').length) {
        const used = await usage(listing, docs);
        gone('toc').filter((id) => used.nodes.has(id)).forEach((id) => lost.push(`仍有段落使用目錄節點 ${id}，它`));
        gone('tag').filter((id) => used.tags.has(id)).forEach((id) => lost.push(`仍有段落使用標籤 ${id}，它`));
    }
    if (lost.length) {
        throw new Error(`沒有儲存：${lost.slice(0, 3).join('、')}已被刪除（共 ${lost.length} 處）。${RELOAD}`);
    }
}
