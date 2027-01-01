// 送出前的檢查，對應 tool/qa2/schema/ 的 canonical.validate 與 check_data.py。
// 訊息只含代號與欄位，不含內容。

function resolve(schema, root) {
    return schema.$ref ? schema.$ref.replace(/^#\//, '').split('/').reduce((n, p) => n[p], root) : schema;
}

const TYPES = {
    object: (v) => v !== null && typeof v === 'object' && !Array.isArray(v),
    array: Array.isArray,
    string: (v) => typeof v === 'string',
    boolean: (v) => typeof v === 'boolean',
    null: (v) => v === null,
    integer: Number.isInteger,
    number: Number.isFinite,
};

export function validate(value, schema, root = schema, path = '$') {
    const node = resolve(schema, root);
    const types = node.type ? [node.type].flat() : [];
    if (types.length && !types.some((t) => TYPES[t](value))) return [`${path}：型別應為 ${types.join('/')}`];
    const errors = [];
    if (node.enum && !node.enum.includes(value)) errors.push(`${path}：不在允許值內`);
    if (typeof value === 'string' && node.pattern && !new RegExp(node.pattern, 'u').test(value)) errors.push(`${path}：格式不符`);
    if (typeof value === 'number' && 'minimum' in node && value < node.minimum) errors.push(`${path}：小於下限`);
    if (TYPES.object(value)) {
        const props = node.properties || {};
        for (const key of node.required || []) if (!(key in value)) errors.push(`${path}：缺少 ${key}`);
        for (const [key, v] of Object.entries(value)) {
            if (Object.hasOwn(props, key)) errors.push(...validate(v, props[key], root, `${path}.${key}`));
            else if (node.additionalProperties === false) errors.push(`${path}：多出 ${key}`);
        }
    }
    if (Array.isArray(value) && node.items) value.forEach((v, i) => errors.push(...validate(v, node.items, root, `${path}[${i}]`)));
    return errors;
}

export function checkSegment(seg, session, schema) {
    const errors = validate(seg, schema.$defs.segment, schema);
    if (errors.length) return errors;
    const lengths = new Map(session.audio_files.map((f) => [f.file, f.duration]));
    const { audio, book } = seg;
    if (audio.none !== !audio.parts.length) errors.push('無音訊標記與區間不符');
    for (const p of audio.parts) {
        if (!lengths.has(p.file)) errors.push('音檔不屬於本場');
        else if (!(p.start < p.end && p.end <= lengths.get(p.file) + 1)) errors.push('音頻區間不合理');
    }
    if ((book.status === 'none') !== (book.origin === null)) errors.push('書稿狀態與來源不符');
    if (book.status === 'none' && (book.q || book.a)) errors.push('沒有書稿狀態卻有書稿文字');
    if (book.status === 'ai' && !book.checks) errors.push('AI 稿沒有檢查結果');
    return errors;
}
