// 逐字差異（Myers）。回傳 [{ op: '=' | '-' | '+', text }]。

const LIMIT = 1500;     // 差異超過這麼多字就改以句子比對，避免長文卡住畫面

export function diff(a, b) {
    return merge(tidy(merge(run(Array.from(a), Array.from(b)) || coarse(a, b))));
}

function run(a, b, limit = LIMIT) {
    let head = 0;
    while (head < a.length && head < b.length && a[head] === b[head]) head++;
    let tail = 0;
    while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail++;
    const middle = myers(a.slice(head, a.length - tail), b.slice(head, b.length - tail), limit);
    if (!middle) return null;
    return [...a.slice(0, head).map((t) => ['=', t]), ...middle, ...a.slice(a.length - tail).map((t) => ['=', t])];
}

function myers(a, b, limit) {
    if (!a.length) return b.map((t) => ['+', t]);
    if (!b.length) return a.map((t) => ['-', t]);
    const max = Math.min(a.length + b.length, limit);
    const at = new Int32Array(2 * max + 3);
    const off = max + 1;
    const trace = [];
    for (let d = 0; d <= max; d++) {
        trace.push(at.slice(off - d - 1, off + d + 2));
        for (let k = -d; k <= d; k += 2) {
            let x = k === -d || (k !== d && at[off + k - 1] < at[off + k + 1]) ? at[off + k + 1] : at[off + k - 1] + 1;
            while (x < a.length && x - k < b.length && a[x] === b[x - k]) x++;
            at[off + k] = x;
            if (x >= a.length && x - k >= b.length) return back(a, b, trace, d);
        }
    }
    return null;
}

function back(a, b, trace, last) {
    const out = [];
    let x = a.length;
    let y = b.length;
    for (let d = last; d > 0; d--) {
        const v = trace[d];
        const get = (k) => v[k + d + 1];
        const k = x - y;
        const from = k === -d || (k !== d && get(k - 1) < get(k + 1)) ? k + 1 : k - 1;
        const px = get(from);
        const py = px - from;
        while (x > px && y > py && x > 0 && y > 0 && a[x - 1] === b[y - 1]) { out.push(['=', a[--x]]); y--; }
        if (from === k + 1) out.push(['+', b[--y]]);
        else out.push(['-', a[--x]]);
    }
    while (x > 0) out.push(['=', a[--x]]);
    return out.reverse();
}

function coarse(a, b) {
    const cut = (s) => s.match(/[^，。！？；\n]*[，。！？；\n]?/g).filter(Boolean);
    const [x, y] = [cut(a), cut(b)];
    return run(x, y, x.length + y.length);
}

// 夾在兩處大改動之間的零星相同字會讓差異難以閱讀，併入前後的改動。
function tidy(parts) {
    const size = (from, step) => {
        let most = 0;
        for (let i = from; parts[i] && parts[i].op !== '='; i += step) most = Math.max(most, parts[i].text.length);
        return most;
    };
    return parts.flatMap((p, i) => {
        const n = p.text.length;
        return p.op === '=' && n <= size(i - 1, -1) && n <= size(i + 1, 1) ? [['-', p.text], ['+', p.text]] : [[p.op, p.text]];
    });
}

function merge(steps) {
    const out = [];
    let minus = '';
    let plus = '';
    const flush = () => {
        if (minus) out.push({ op: '-', text: minus });
        if (plus) out.push({ op: '+', text: plus });
        minus = plus = '';
    };
    for (const [op, text] of steps) {
        if (op === '-') minus += text;
        else if (op === '+') plus += text;
        else {
            flush();
            if (out.at(-1)?.op === '=') out.at(-1).text += text;
            else out.push({ op, text });
        }
    }
    flush();
    return out;
}
