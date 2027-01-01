// qa2_data 的固定序列化（canonical.py 的 JavaScript 版，規則說明見該檔）。

function resolve(schema, root) {
    if (!schema.$ref) return schema;
    return schema.$ref.replace(/^#\//, '').split('/').reduce((node, part) => node[part], root);
}

// Python 的 sorted() 依碼位排序，JavaScript 預設依 UTF-16 單位，補充平面字元的順序會不同。
function byCodePoint(a, b) {
    const x = Array.from(a, (c) => c.codePointAt(0));
    const y = Array.from(b, (c) => c.codePointAt(0));
    for (let i = 0; i < Math.min(x.length, y.length); i++) {
        if (x[i] !== y[i]) return x[i] - y[i];
    }
    return x.length - y.length;
}

// 不用一般物件承載結果：JavaScript 會把像整數的鍵排到最前面。
function write(value, schema, root, indent) {
    const node = resolve(schema || {}, root);
    const inner = indent + '  ';
    if (Array.isArray(value)) {
        if (!value.length) return '[]';
        const rows = value.map((v) => inner + write(v, node.items, root, inner));
        return '[\n' + rows.join(',\n') + '\n' + indent + ']';
    }
    if (value !== null && typeof value === 'object') {
        const props = node.properties || {};
        const extra = typeof node.additionalProperties === 'object' ? node.additionalProperties : {};
        const has = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
        const keys = Object.keys(props).filter((k) => has(value, k))
            .concat(Object.keys(value).filter((k) => !has(props, k)).sort(byCodePoint));
        if (!keys.length) return '{}';
        const rows = keys.map((k) => inner + JSON.stringify(k) + ': '
            + write(value[k], has(props, k) ? props[k] : extra, root, inner));
        return '{\n' + rows.join(',\n') + '\n' + indent + '}';
    }
    return JSON.stringify(value);
}

export function dumps(value, schema) {
    return write(value, schema, schema, '') + '\n';
}
