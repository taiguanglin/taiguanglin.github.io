// 首繪前套用語言、配色與閱讀設定。以同步 <script> 載入，不可加 defer。
// 偏好的鍵名與現有電子書相同（tgl-lang、darkMode、fontStep、lineHeight、contentWidth），讀者不必重新設定。
(function (global) {
    'use strict';
    var root = document.documentElement;
    var page = root.dataset.lang;

    function get(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
    function set(key, value) {
        try { value === null ? localStorage.removeItem(key) : localStorage.setItem(key, value); } catch (e) { /* 無痕模式 */ }
    }

    // 沒有偏好時只看中文語系；其他語系（含搜尋引擎）停在原本的頁面
    function wanted() {
        var asked = new URLSearchParams(location.search).get('lang');
        if (asked !== 'simp' && asked !== 'trad') asked = get('tgl-lang');
        if (asked === 'simp' || asked === 'trad') return asked === 'trad' ? 't' : 's';
        var list = navigator.languages || [navigator.language || ''];
        for (var i = 0; i < list.length; i++) {
            var l = String(list[i]).toLowerCase();
            if (l.indexOf('zh') === 0) return /hant|tw|hk|mo/.test(l) ? 't' : 's';
        }
        return page;
    }

    var lang = wanted();
    if (root.dataset.page !== 's' && lang !== page) {
        var path = location.pathname.replace(/\/$/, '/index.html');
        var to = lang === 't' ? path.replace(/\.html$/, '_trad.html') : path.replace(/_trad\.html$/, '.html');
        if (to !== path) location.replace(to + location.search + location.hash);
    }

    // 預設字級與行長沿用現有電子書的階梯
    function base() {
        var w = global.innerWidth, touch = global.matchMedia('(pointer: coarse)').matches;
        return w <= 400 ? 19 : w <= 600 ? 18 : w <= 768 || touch ? 19 : 20;
    }
    var dark = global.matchMedia('(prefers-color-scheme: dark)');

    function apply() {
        var theme = get('darkMode');
        root.classList.toggle('dark', theme === 'true' || (theme !== 'false' && dark.matches));
        var size = Math.max(14, Math.min(28, base() + 2 * (parseInt(get('fontStep'), 10) || 0)));
        var width = parseInt(get('contentWidth'), 10) || Math.max(600, Math.min(1000, 40 * size + 34));
        root.style.setProperty('--fs', size + 'px');
        root.style.setProperty('--lh', parseFloat(get('lineHeight')) || 1.8);
        root.style.setProperty('--width', width + 'px');
    }

    // ---- 目錄：版面與展開狀態都要在首繪前決定，元件本身在 toc.js ----

    // 讀者自己展開過的節點；檔名同目錄（new、legacy、date）
    function opened(name) {
        try {
            var keys = JSON.parse(get('qa2-toc-' + name));
            return Array.isArray(keys) ? keys : [];
        } catch (e) { return []; }
    }
    function unfold(tree) {
        var keys = opened(tree.dataset.toc);
        tree.querySelectorAll('details').forEach(function (d) { d.open = keys.indexOf(d.dataset.key) >= 0; });
    }

    // ---- 段落的日期順序：同一天的段落維持原順序，追問才不會倒過來 ----

    function byDate(rows, day) {
        var sign = get('qa2-order') === 'desc' ? -1 : 1;
        return rows.slice().sort(function (a, b) {
            var x = day(a), y = day(b);
            return x === y ? 0 : x < y ? -sign : sign;
        });
    }
    function paintOrder() {
        var now = get('qa2-order') === 'desc' ? 'desc' : 'asc';
        document.querySelectorAll('.order button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.order === now); });
    }
    // 靜態頁直接移動段落
    function order() {
        var box = document.querySelector('.segs');
        byDate(Array.from(box.children), function (el) { return el.querySelector('.from').hash.slice(6, 16); })
            .forEach(function (el) { box.appendChild(el); });
        paintOrder();
    }

    var kind = root.dataset.page;
    root.classList.toggle('reading', kind === 'section' || (kind === 'view' && /^#(legacy|date)=/.test(location.hash)));
    root.classList.toggle('noside', get('qa2-side') === 'off');
    root.classList.add('js');
    apply();
    dark.addEventListener('change', apply);
    global.QA2 = { get: get, set: set, apply: apply, lang: lang, opened: opened, unfold: unfold,
        byDate: byDate, paintOrder: paintOrder, order: order };
})(window);
