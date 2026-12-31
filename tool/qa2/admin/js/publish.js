// 已存到 main、但讀者頁還沒重建的段落。
//
// 只需要 qa2/build_manifest.json 的 source_commit：拿那次提交的檔案清單與現在的 main
// 比較，再逐段比對有變動的檔案。這樣不必和建置程式約定雜湊的算法。
import { DATA } from './config.js';
import { changedUnits } from './merge.js';
import { same } from './model.js';

const MANIFEST = 'qa2/build_manifest.json';
const SEGMENTS = DATA + 'segments/';
const memo = new Map();

/**
 * state：none（還沒有發布過）| unknown（清單沒有可用的提交編號）| many（檔案太多，等使用者按了再算）| ok
 */
export async function unpublished(store, { limit = Infinity } = {}) {
    const text = await store.fetchSite(MANIFEST);
    if (text === null) return { state: 'none' };
    let commit;
    try { commit = JSON.parse(text).source_commit; } catch { /* 視為格式不符 */ }
    if (!/^[0-9a-f]{40}$/.test(commit || '')) return { state: 'unknown' };

    const { listing, github } = store;
    if (commit === store.head.commit) return { state: 'ok', commit, segments: [], docs: [] };
    let old;
    try {
        old = await github.listAt(commit, DATA);
    } catch (error) {
        if (error.kind === 'missing' || error.kind === 'invalid') return { state: 'unknown', commit };
        throw error;
    }
    const changed = [...new Set([...listing.keys(), ...old.keys()])].filter((p) => listing.get(p) !== old.get(p)).sort();
    const files = changed.filter((p) => p.startsWith(SEGMENTS));
    const docs = changed.filter((p) => !p.startsWith(SEGMENTS)).map((p) => p.slice(DATA.length));
    if (files.length > limit) return { state: 'many', commit, files: files.length, docs };

    const segments = [];
    for (const path of files) {
        const key = `${old.get(path)} ${listing.get(path)}`;
        if (!memo.has(key)) {
            const before = old.has(path) ? JSON.parse(await github.blob(old.get(path))).segments : [];
            const after = listing.has(path) ? JSON.parse(await store.text(path)).segments : [];
            const was = new Map(before.map((s) => [s.id, s]));
            memo.set(key, after.filter((s) => !same(was.get(s.id), s))
                .map((s) => ({ id: s.id, units: changedUnits('segment', was.get(s.id), s).map((u) => u.label) })));
        }
        segments.push(...memo.get(key));
    }
    return { state: 'ok', commit, segments, docs };
}
