/* TaiGuangLin — sitewide Traditional/Simplified Chinese switching.
 *
 * Behaviour:
 *  - Preference resolution: localStorage('tgl-lang') > navigator.languages
 *    (zh-Hans / zh-CN / zh-SG / zh-MY → simp; other zh → trad; non-zh → trad).
 *  - Ebook areas (/wenda2_ebook/, /ebook/) already ship dual static pages
 *    (XX.html = simp, XX_trad.html = trad). There we redirect to the page
 *    matching the preference and persist the choice when the built-in
 *    .lang-switch links are clicked.
 *  - All other pages convert in place with OpenCC (opencc-js), in BOTH
 *    directions: authored text may be a mix (site chrome is Traditional, some
 *    article bodies are Simplified), and each text node is converted from its
 *    captured original toward the target script. A floating toggle button
 *    switches back and forth; the choice is remembered.
 */
(function () {
    'use strict';

    var STORAGE_KEY = 'tgl-lang';
    /* local first (jsDelivr 在部分網路環境不可達), CDN as fallback */
    var OPENCC_URLS = [
        '/vendor/opencc-full.js',
        'https://cdn.jsdelivr.net/npm/opencc-js@1.0.5/dist/umd/full.js',
        'https://unpkg.com/opencc-js@1.0.5/dist/umd/full.js'
    ];
    var EBOOK_DIRS = ['/wenda2_ebook/', '/ebook/'];

    /* ---------- preference ---------- */
    function getStored() {
        try { return localStorage.getItem(STORAGE_KEY); } catch (e) { return null; }
    }
    function setStored(v) {
        try { localStorage.setItem(STORAGE_KEY, v); } catch (e) { /* private mode */ }
    }
    function detect() {
        var langs = navigator.languages || [navigator.language || ''];
        for (var i = 0; i < langs.length; i++) {
            var l = String(langs[i]).toLowerCase();
            if (l.indexOf('zh') !== 0) continue;
            if (l.indexOf('hans') !== -1) return 'simp';
            if (l.indexOf('hant') !== -1) return 'trad';
            if (/(zh-)?(cn|sg|my)/.test(l) || l === 'zh') return 'simp';
            return 'trad'; /* zh-TW / zh-HK / zh-MO ... */
        }
        return 'trad';
    }
    var pref = null;
    /* explicit ?lang=simp|trad wins for the current view (not stored) */
    try {
        var qp = new URLSearchParams(location.search).get('lang');
        if (qp === 'simp' || qp === 'trad') pref = qp;
    } catch (e) { /* very old browsers */ }
    if (!pref) pref = getStored();
    if (pref !== 'trad' && pref !== 'simp') { pref = detect(); }

    var path = location.pathname;
    var isEbook = EBOOK_DIRS.some(function (d) { return path.indexOf(d) === 0; });

    /* ---------- ebook mode: redirect between dual pages ---------- */
    if (isEbook) {
        /* directory URL (/ebook/) serves index.html — normalise first */
        var eff = /\/$/.test(path) ? path + 'index.html' : path;
        var m = eff.match(/^(.*?)(_trad)?\.html?$/i);
        if (m) {
            var base = m[1], isTradPage = !!m[2];
            var wantTrad = pref === 'trad';
            if (wantTrad !== isTradPage) {
                var target = wantTrad ? base + '_trad.html' : base + '.html';
                /* 帶錨點進來時（例如首頁「每日精選」的「前往原文」→ ebook/…_trad.html#p-xxx）：
                 * 繁簡雙頁的段落 id 由同一份來源產生、完全相同（逐檔比對 11+22 組皆一致），
                 * 所以直接把 hash 帶過去，讓瀏覽器原生錨點跳轉接手。
                 *
                 * 這裡「不能」走下面的 langjump：本檔是 defer，執行時瀏覽器通常還沒
                 * 套用片段捲動（scrollY 仍是 0），量到的位置會是整本書的頁首 ——
                 * 等於把「跳到該段」變成「跳到目錄」，正是前往原文失效的原因。 */
                if (location.hash && location.hash.length > 1) {
                    location.replace(target + location.search + location.hash);
                    return;
                }
                /* U10 簡繁切換保留閱讀位置：記下目前最近的標題錨點與捲動比例，
                 * 目標頁的 11-search-return.js 據此原位恢復。 */
                try {
                    var jump = { id: null, frac: 0 };
                    var doc = document.documentElement;
                    var total = doc.scrollHeight - window.innerHeight;
                    jump.frac = total > 0 ? (window.pageYOffset || 0) / total : 0;
                    var hs = document.querySelectorAll('h1[id], h2[id], h3[id], h4[id]');
                    for (var i = 0; i < hs.length; i++) {
                        if (hs[i].getBoundingClientRect().top <= 120) jump.id = hs[i].id;
                        else break;
                    }
                    sessionStorage.setItem('w2e:langjump', JSON.stringify(jump));
                } catch (e) { /* ignore */ }
                location.replace(target + location.search);
                return;
            }
        }
        /* remember choice when the page's own switch links are used */
        document.addEventListener('click', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('.lang-switch a') : null;
            if (!a) return;
            var t = (a.textContent || '').trim();
            if (t.indexOf('简体') !== -1 || t.indexOf('簡體') !== -1) setStored('simp');
            else if (t.indexOf('繁體') !== -1 || t.indexOf('繁体') !== -1) setStored('trad');
        }, true);
        /* also persist when any link points to a _trad / non-_trad counterpart */
        document.addEventListener('click', function (e) {
            var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
            if (!a) return;
            var href = a.getAttribute('href') || '';
            if (/_trad\.html/.test(href)) setStored('trad');
        }, true);
        return;
    }

    /* ---------- regular pages: in-place conversion ---------- */
    /* Displayed script, defaulting to the page's authored language. */
    var variant = 'trad';
    var working = null;      /* in-flight conversion promise (serialises toggles) */
    var openccLoading = null;
    var observer = null;

    function loadOpenCC() {
        if (openccLoading) return openccLoading;
        openccLoading = new Promise(function (resolve, reject) {
            if (window.OpenCC) { resolve(); return; }
            var i = 0;
            (function tryNext() {
                if (window.OpenCC) { resolve(); return; }
                if (i >= OPENCC_URLS.length) {
                    reject(new Error('OpenCC load failed from all sources'));
                    return;
                }
                var s = document.createElement('script');
                s.src = OPENCC_URLS[i++];
                s.onload = function () { resolve(); };
                s.onerror = function () { s.remove(); tryNext(); };
                document.head.appendChild(s);
            })();
        });
        return openccLoading;
    }

    /* Two directional converters: pages may be a MIX — site chrome is
     * Traditional but some article bodies (e.g. 實修故事 源自簡體原稿) are
     * Simplified. Each text node's original string is captured once, then
     * re-converted from that original in the chosen direction, so switching
     * back and forth is always correct regardless of the authored script. */
    var tw2cn = null, cn2tw = null;
    /* ---------- 一對多誤轉修正（與 tool/word2ebook/utils/i18n_utils.py 同源） ----------
     * OpenCC 的 cn→tw 與 Python 的 s2tw/s2twp 一樣，會在某些前綴後把一簡多繁字
     * 誤轉：只→隻（别只坐→別隻坐）、发→髮（乱发愿→亂髮願）、后→後漏轉
     * （东西后→東西后）、里→裡漏轉（剧本里写的→劇本里寫的）。以下四個修正層
     * 與 i18n_utils.py 同源同字集，兩份必須同步維護：
     *   - 副詞「只」後面接動詞／助動詞；量詞「隻」前面是數詞／量詞性指示詞、
     *     後面接名詞 → 「隻」的後一字在副詞後接字集合、且前一字非數量詞時改回
     *     「只」；固定詞（隻字、隻身、隻手、船隻…）自然保留。
     *   - 「髮」後接髮類名詞、或前接毛髮修飾字時保留，其餘改回「發」。
     *   - 「后」前接皇后類字、或後接皇后類名詞時保留，其餘改成「後」。
     *   - 「里」前接「裡面」類前綴時改成「裡」；距離／音譯「里」保留。
     * 用字元迴圈而非 regex lookbehind，避免舊瀏覽器（Safari < 16.4）語法錯誤。 */
    var ZHI_MEASURE =
        '一二三四五六七八九十兩零百千萬億幾數壹貳參肆伍陸柒捌玖拾０１２３４５６７８９0123456789' +
        '多第半每另某各此';
    var ZHI_FOLLOWER =
        '能會要可得想須應該肯願是有好不在知道說講念唸寫認看去下度吃喝給做求等待差欠' +
        '顧管剩怕見為留談聽針受跟提叫過關放思接穿傳夠允動信走用把將顯對供選挑問答' +
        '立覺靠考更授屬坐支取加建消創打向專' +
        '修讓買賣睡站練幫來停存當限許記';
    var FA_FOLLOWER =
        '願現生出音揮作展菩善悶火熱財明動言表射放送芽炎燒洩誓怒愁呆抖達號脾瘋楞起揚緊哮酵汗黃脹';
    var FA_HAIR_PREV = '頭白脫長短掉毛理染燙捲金黑銀假鬚削落洗護美禿鬢結披散束拔';
    var FA_HAIR_NEXT = '際型絲夾膠根量質色梢網飾辮';
    var QUEEN_PREV = '皇太呂武蟻王神褒妲媽';
    var QUEEN_NEXT = '土羿稷冠宮娘妃主座';
    var LI_INSIDE_PREV = '本道會角方場子迴穴識經向梅相包';
    var YUN_SAY_NEXT = '：:';
    var MIAN_FACE_NEXT = '容部對臨向貌目孔色前';
    /* 文言「咸」（皆、都）被 OpenCC 過度轉成「鹹」（saltiness）的修正
     * （與 i18n_utils._XIAN_ALL_RE 同步）：後接文言副詞／動詞者改「咸」，
     * 「鹹味／鹹淡／鹹菜／太鹹」等鹽味用法不動。 */
    var XIAN_ALL_FOLLOWER = '是皆有言起哀作覺看物升勸所';
    /* 「云」（說）與「麵」（臉義）修正如上：簡體「云」兼表說／雲，往返後
     * 「師云：」全被寫成「師雲：」——引句冒號前的「雲」改回「云」；簡體
     * 「面」兼表臉／麵，「面貌和面容」被寫成「麵容」——臉義接字前的「麵」
     * 改回「面」。真正的雲（雲朵／虛雲和尚）與麵（麵條／泡麵）不受影響。 */
    function _inSet(set, ch) { return !!ch && set.indexOf(ch) !== -1; }
    function fixOnlyZhi(text) {
        if (text.indexOf('隻') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '隻' && !_inSet(ZHI_MEASURE, i > 0 ? text.charAt(i - 1) : '') &&
                _inSet(ZHI_FOLLOWER, text.charAt(i + 1) || '')) {
                out += '只';
                continue;
            }
            out += ch;
        }
        return out;
    }
    function fixFaHair(text) {
        if (text.indexOf('髮') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '髮') {
                var nxt = text.charAt(i + 1) || '';
                var prev = i > 0 ? text.charAt(i - 1) : '';
                if (_inSet(FA_FOLLOWER, nxt) ||
                    (!_inSet(FA_HAIR_PREV, prev) && !_inSet(FA_HAIR_NEXT, nxt))) {
                    out += '發';
                    continue;
                }
            }
            out += ch;
        }
        return out;
    }
    function fixHou(text) {
        if (text.indexOf('后') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '后' && !_inSet(QUEEN_PREV, i > 0 ? text.charAt(i - 1) : '') &&
                !_inSet(QUEEN_NEXT, text.charAt(i + 1) || '')) {
                out += '後';
                continue;
            }
            out += ch;
        }
        return out;
    }
    function fixLi(text) {
        if (text.indexOf('里') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '里' && _inSet(LI_INSIDE_PREV, i > 0 ? text.charAt(i - 1) : '')) {
                out += '裡';
                continue;
            }
            out += ch;
        }
        return out;
    }
    function fixYun(text) {
        if (text.indexOf('雲') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '雲' && _inSet(YUN_SAY_NEXT, text.charAt(i + 1) || '')) {
                out += '云';
                continue;
            }
            out += ch;
        }
        return out;
    }
    function fixMian(text) {
        if (text.indexOf('麵') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '麵' && _inSet(MIAN_FACE_NEXT, text.charAt(i + 1) || '')) {
                out += '面';
                continue;
            }
            out += ch;
        }
        return out;
    }
    /* OpenCC cn→tw 把簡體「干」（做）誤轉成「乾」（乾燥）的修正
     * （與 i18n_utils._fix_gan_overconversion 同步，兩份須一致）。
     * 做義的「乾的／乾死／乾沒了／乾完了／乾點」→「幹…」；
     * 干犯義「不可乾的」→「不可干的」（同「幹預→干預、干涉、干擾」慣例）；
     * 乾燥義（「是乾的」「吃乾的」「乾的米飯／河」「快乾的」）與乾燥義固定詞
     * （乾淨、乾脆、乾坐、乾隆、乾闥婆…）不動。
     * 不用 lookbehind（Safari < 16.4 不支援），改以字元位置判斷前文。 */
    var GAN_DRY_NEXT = '米飯河';
    var GAN_DRY_COPULA = '是吃';
    var GAN_CLAUSE_END = '，。！？；、：,.!?;:';
    function fixGan(text) {
        if (text.indexOf('乾') === -1) return text;
        text = text.split('不可乾的').join('不可干的');
        text = text.replace(/乾(死|沒了|完了|點)/g, '幹$1');
        /* OpenCC 片語字典漏轉的做義固定詞（與 i18n_utils._GAN_DO_WORDS 同步） */
        text = text.split('乾活').join('幹活');
        text = text.split('乾等').join('幹等');
        text = text.split('乾沒用').join('幹沒用');
        text = text.split('乾得很好').join('幹得很好');
        var out = '';
        var idx = 0;
        var re = /乾的/g;
        var m;
        while ((m = re.exec(text)) !== null) {
            var prev = m.index > 0 ? text.charAt(m.index - 1) : '';
            var next = text.charAt(m.index + 2) || '';
            var dry = (next !== '' && GAN_DRY_NEXT.indexOf(next) !== -1) ||
                      (GAN_DRY_COPULA.indexOf(prev) !== -1 &&
                       (next === '' || GAN_CLAUSE_END.indexOf(next) !== -1));
            out += text.slice(idx, m.index) + (dry ? '乾的' : '幹的');
            idx = m.index + 2;
        }
        out += text.slice(idx);
        return out;
    }
    function fixXian(text) {
        if (text.indexOf('鹹') === -1) return text;
        var out = '';
        for (var i = 0; i < text.length; i++) {
            var ch = text.charAt(i);
            if (ch === '鹹' && _inSet(XIAN_ALL_FOLLOWER, text.charAt(i + 1) || '')) {
                out += '咸';
                continue;
            }
            out += ch;
        }
        return out;
    }
    /* 殘留的動詞義「舍」改「捨」；房舍義／名相／咒音保留。
     * 與 i18n_utils._SHE_KEEP_RE 同源，須同步維護。 */
    var SHE_KEEP_RE = /舍利|精舍|舍衛|舍宅|奪舍|俱舍|拘舍離|盧舍那|毗缽舍那|毗婆舍那|舍摩他|耶舍|迦舍|婆舍斯多|王舍|舍吾|毗舍|吠舍|鹿子母舍|無為舍|淫舍|宿舍|舍友|牛舍|貓舍|房舍|屋舍|校舍|農舍|茅舍|田舍|鄰舍|旅舍|客舍|館舍|舍監|舍弟|舍妹|舍親|寒舍|敝舍|魔王來住舍|魔在舍|從舍而出|“舍”是房|稱之為“舍”|吽舍|心想舍就舍|舍的發音|舍正確讀音|加“舍”|加"舍"|加「舍」|加『舍』|加個舍|加舍/g;
    function fixShe(text) {
        if (text.indexOf('舍') === -1) return text;
        var out = '';
        var last = 0;
        var m;
        SHE_KEEP_RE.lastIndex = 0;
        while ((m = SHE_KEEP_RE.exec(text)) !== null) {
            out += text.slice(last, m.index).split('舍').join('捨');
            out += m[0];
            last = m.index + m[0].length;
        }
        out += text.slice(last).split('舍').join('捨');
        return out;
    }
    /* 睡意義「困」→「睏」語境修正（2026-12-27 使用者裁定；與
     * i18n_utils._fix_kun_overconversion 同步，兩份規則須一致）。
     * 非睡意義固定詞（困難／困惑／困擾／困境／困住／困在／圍困／貧困／
     * 困局／困窘／困苦…）與受困義（困了我好幾年、困到那個地方）保留「困」；
     * 其餘依程度副詞、後接 了／得／的／意，或鄰近睡眠／精神／身體線索改「睏」。 */
    var KUN_PROTECT_WORDS = [
        '困難', '困惑', '困擾', '困境', '困窘', '困局', '困厄', '困獸',
        '困苦', '困頓', '貧困', '窮困', '困乏', '撫困', '困阻', '困窮',
        '困住', '困在', '困於', '困于', '困入', '困進', '困进', '困著',
        '困着', '困得住', '困不得', '困不住', '困不了', '困不著',
        '困不着', '困不死', '困得了', '圍困', '受困', '被困', '交困',
        '久困', '困死', '困守', '所困', '酸困', '濕困', '大困龍'
    ];
    var KUN_LE_TRAP_WORDS = ['我', '你', '他', '她', '它', '人', '眾', '众', '自己', '大家', '所有人'];
    var KUN_DEGREE_BEFORE_RE = /(?:很|太|好|挺|更|最|真|都|又|也|還|还|不|沒|没|有點|有点|有些|特別|特别|非常|十分|比較|比较|容易|愛|爱|發|发|犯|經常|经常|總是|总是|老是|常常|時常|时常|突然|忽然|感覺|感觉|覺得|觉得|感到|會|会|變得|变得|開始|开始|越來越|越来越|越|相當|相当|異常|异常|極|极|超|特|蠻|蛮|頗|颇|可|極度|极度|超級|超级)$/;
    var KUN_SLEEP_CUE_RE = /睡|醒|眠|夢|梦|哈欠|眼皮|眼睛|精神|疲勞|疲劳|疲憊|疲惫|疲乏|乏力|累|昏沉|昏|缺氧|呼吸|打坐|坐禪|坐禅|念經|念经|讀經|读经|誦經|诵经|念佛|念咒|念《|讀《|读《|聽經|听经|早課|早课|上班|開車|开车|熬夜|晚上|白天|中午|早上|早晨|凌晨|飯後|饭后|吃飽|吃饱|吃多|體能|体能|能量|休息|提神|清醒|腦袋|脑袋|頭昏|头昏|身體|身体|意識|意识|注意力|專注|专注|誦|讀|读|看小說|看小说|高速|午睡|睡前|入睡|失眠|睡意|打盹|瞌睡|賴床|赖床|起床|起不來|起不来|想睡|躺|蔫|乏/;
    var KUN_SLEEP_AFTER_RE = /睡|醒|眠|夢|梦|哈欠|眼皮|眼睛|精神|疲勞|疲劳|疲憊|疲惫|乏力|昏沉|缺氧|打坐|念經|念经|讀經|读经|念佛|念咒|早課|早课|上班|開車|开车|晚上|白天|中午|早上|早晨|凌晨|飯後|饭后|吃飽|吃饱|休息|提神|清醒|腦袋|脑袋|身體|身体|意識|意识|累|躺|上課|上课|工作|讀書|读书/;
    var KUN_SLEEP_DAO_RE = /^(?:必須|必须|要睡|眼皮|不行|受不了|睡|醒|起不|睜不|睁不|馬上|马上|快|要命|極了|极了|不行了|沒法|没法|不能|死|昏|頭|头|眼睛|整晚|一整天|好幾|好几|中午|晚上)/;
    var KUN_BARE_BEFORE_RE = /(?:出現|出现|有|感覺|感觉|覺得|觉得|感到|整個人|整个人|白天|晚上|中午|早上|飯後|饭后|醒來|醒来|睡醒)$/;
    var KUN_CAUSE_BEFORE_RE = /(?:讓|让|使)(?:你|我|他|她|人)?$/;
    var KUN_PUNCT = '，。！？；、：,.!?;:';
    var KUN_CONNECTIVES = '就也又才但或而';
    function fixKun(text) {
        if (text.indexOf('困') === -1) return text;
        var protectedPos = {};
        for (var wi = 0; wi < KUN_PROTECT_WORDS.length; wi++) {
            var word = KUN_PROTECT_WORDS[wi];
            var from = 0, idx;
            while ((idx = text.indexOf(word, from)) !== -1) {
                for (var k = idx; k < idx + word.length; k++) protectedPos[k] = true;
                from = idx + 1;
            }
        }
        var out = '', last = 0;
        for (var i = 0; i < text.length; i++) {
            if (text.charAt(i) !== '困' || protectedPos[i]) continue;
            if (text.substr(i, 2) === '困了') {
                var rest = text.slice(i + 2);
                var trap = false;
                for (var t = 0; t < KUN_LE_TRAP_WORDS.length; t++) {
                    if (rest.indexOf(KUN_LE_TRAP_WORDS[t]) === 0) { trap = true; break; }
                }
                if (trap) continue;
            }
            var prev1 = i > 0 ? text.charAt(i - 1) : '';
            var nxt = text.slice(i + 1, i + 6);
            var after1 = text.charAt(i + 1);
            var convert = false;
            var pre4 = text.slice(Math.max(0, i - 4), i);
            if (prev1 && '犯發发愛爱'.indexOf(prev1) !== -1) convert = true;
            else if (nxt.indexOf('了') === 0 || nxt.indexOf('得') === 0 ||
                     nxt.indexOf('意') === 0 || nxt.indexOf('倦') === 0) convert = true;
            else if (nxt.indexOf('的') === 0) {
                convert = !(prev1 && '所被受為为爲'.indexOf(prev1) !== -1);
            } else if (nxt.indexOf('不困') === 0 || nxt.indexOf('不睏') === 0) convert = true;
            else if (after1 && KUN_CONNECTIVES.indexOf(after1) !== -1) convert = true;
            else if (nxt.indexOf('到') === 0) {
                var pre10 = text.slice(Math.max(0, i - 10), i);
                var after14 = text.slice(i + 2, i + 14);
                if (!(prev1 && '被把將将讓让'.indexOf(prev1) !== -1)) {
                    if (KUN_SLEEP_DAO_RE.test(after14) ||
                        KUN_SLEEP_CUE_RE.test(pre10) ||
                        KUN_SLEEP_CUE_RE.test(after14) ||
                        KUN_DEGREE_BEFORE_RE.test(pre4)) convert = true;
                }
            }
            if (!convert && KUN_DEGREE_BEFORE_RE.test(pre4)) convert = true;
            if (!convert) {
                var pre12 = text.slice(Math.max(0, i - 12), i);
                var after12 = text.slice(i + 1, i + 13);
                if (KUN_SLEEP_CUE_RE.test(pre12) || KUN_SLEEP_AFTER_RE.test(after12)) convert = true;
            }
            if (!convert && KUN_CAUSE_BEFORE_RE.test(pre4)) convert = true;
            if (!convert && ((after1 !== '' && KUN_PUNCT.indexOf(after1) !== -1) || nxt === '')) {
                var pre8 = text.slice(Math.max(0, i - 8), i);
                if (KUN_BARE_BEFORE_RE.test(pre8) ||
                    (pre8 && '或和及'.indexOf(pre8.charAt(pre8.length - 1)) !== -1)) convert = true;
            }
            if (convert) {
                out += text.slice(last, i) + '睏';
                last = i + 1;
            }
        }
        if (last === 0) return text;
        return out + text.slice(last);
    }
    /* 詞層級誤轉／片語劫持殘留（與 i18n_utils.variant_char_map 同源，須同步）。
     * 順序即替換順序：長詞在前。 */
    var PHRASE_FIXES = [
        ['復雜', '複雜'], ['乾擾', '干擾'], ['盡量', '儘量'],
        /* 「乾點」（乾點事＝幹點事）——與 i18n_utils.variant_char_map 同步 */
        ['直麵人生', '直面人生'],
        /* 量詞前綴（一／多…）壓住的副詞「只」（與 i18n_utils._CONTEXT_FIXES 同步） */
        ['最多隻能', '最多只能'], ['最多隻是', '最多只是'],
        ['差不多隻有', '差不多只有'], ['業很多隻能', '業很多只能'],
        ['三幹大幹世界', '三千大千世界'], ['幹世界', '千世界'],
        /* OpenCC 逐字把「霉」映射成「黴」；台灣教育部作「倒楣」（與 i18n_utils
         * 同步，2026-12-22）。 */
        ['倒大黴', '倒大楣'], ['倒黴', '倒楣'],
        ['倒大霉', '倒大楣'], ['倒霉', '倒楣'], ['倒霉蛋', '倒楣蛋'],
        /* 「威音王」是佛名，「威音王后」＝威音王＋之後（非皇后義）；
         * 「踩著自己的頭髮過去」＝頭髮義（與 _CONTEXT_FIXES 同步） */
        ['威音王后', '威音王後'], ['的頭發過去', '的頭髮過去'],
        /* 「干」＝做義時，OpenCC 把「要干了／不要干了」誤轉成「要乾了／不要乾了」
         * （乾燥義的「烤乾了／弄乾了／曬乾了」正確，不動）。與 _CONTEXT_FIXES 同步。 */
        ['這個事要乾了', '這個事要幹了'], ['這種就不要乾了', '這種就不要幹了'],
        /* 「信息」在此句指傳送訊息；台灣也通行「信息」，不改為 IT 義「資訊」。 */
        ['我也替你發資訊了', '我也替你發信息了'],
        /* 2026-12 佛學術語／一簡多繁高信心修正（與 i18n_utils 同步） */
        ['複次', '復次'], ['複仇', '復仇'], ['佔察', '占察'], ['佈', '布'],
        /* MOE 標準正體用「布」（佈為異體字）：佈施→布施、遍佈→遍布、
         * 分佈→分布、公佈→公布、宣佈→宣布、頒佈→頒布、廣佈→廣布、
         * 流佈→流布、佈滿→布滿、佈局→布局、佈置→布置、佈景→布景、
         * 佈道→布道、開誠佈公→開誠布公…（與 i18n_utils.variant_char_map 同步）。 */
        ['心髒', '心臟'], ['曆史', '歷史'], ['曆代', '歷代'], ['曆經', '歷經'],
        ['嚐試', '嘗試'], ['如被幹草', '如被乾草'],
        ['亦複名為', '亦復名為'], ['云何複名', '云何復名'], ['如來複說', '如來復說'],
        ['重複悲淚', '重復悲淚'], ['雖複本來金', '雖復本來金'], ['複習彼觀', '復習彼觀'],
        ['女朋友複合', '女朋友復合'], ['執著複合', '執著復合'], ['神差複合', '神差復合'],
        ['空華若覆滅', '空華若復滅'], ['則覆滅除', '則復滅除'], ['為覆在處', '為復在處'],
        ['生已而覆滅', '生已而復滅'],
        ['覆原不復原', '復原不復原'], ['每天覆發', '每天復發'], ['馬上覆活', '馬上復活'],
        ['敲一百下鍾', '敲一百下鐘'], ['兩個鍾以內', '兩個鐘以內'],
        ['鹹起噁心', '咸起惡心'], ['咸起噁心', '咸起惡心'],
        ['噁心出佛身血', '惡心出佛身血'], ['無漏噁心', '無漏惡心'],
        ['無漏的噁心', '無漏的惡心'], ['“不善心”是噁心', '“不善心”是惡心'],
        ['生起一念噁心', '生起一念惡心'],
        ['我若向修羅，噁心自調伏', '我若向修羅，惡心自調伏'],
        ['都起了噁心', '都起了惡心'],
        ['傷害其他眾生的那種噁心', '傷害其他眾生的那種惡心'],
        ['不能帶著噁心想要驅趕他們', '不能帶著惡心想要驅趕他們'],
        /* ── 2026-12-22 深度錯字複查（第二輪）：s2twp 殘留漏轉（與 i18n_utils
         * _CONTEXT_FIXES 同步）── */
        ['專注于', '專注於'], ['執著于', '執著於'],
        /* 「雇佣」台灣教育部作「僱傭」；「么蛾子」台灣作「幺蛾子」（與 i18n_utils 同步） */
        ['雇傭', '僱傭'], ['雇佣', '僱傭'], ['么蛾子', '幺蛾子'], ['麼蛾子', '幺蛾子'],
        /* ── 2026-12-22 第三輪 MOE 標準用字（與 i18n_utils._CONTEXT_FIXES／
         * variant_char_map 同步）── */
        /* 「黏」MOE 標準（黏稠／黏液／黏住；「粘」台灣幾乎不用） */
        ['粘', '黏'],
        /* 「占」MOE 只用於占卜義；佔據／佔有義作「佔」（占卜／占察 不受影響） */
        ['占據', '佔據'], ['占主導', '佔主導'], ['占人錢財', '佔人錢財'],
        /* 「週末」（周邊／周圍／周遭 保留「周」） */
        ['周末', '週末'],
        /* 「痠」身體痠麻脹痛義（心酸／胃酸 不受影響） */
        ['酸脹', '痠脹'], ['酸酸脹脹', '痠痠脹脹'],
        /* 「託付」（委託／拜託／寄託 同） */
        ['托付', '託付'],
        /* 「薑棗茶」的薑（姜太公／阿姜查 為姓氏音譯，不受影響） */
        ['姜棗茶', '薑棗茶'],
        /* 「點讚」（稱讚／讚歎 已正確；贊同／香贊 不受影響） */
        ['點贊', '點讚'],
        /* 「嚮往」「瀰漫」 */
        ['向往', '嚮往'], ['彌漫', '瀰漫'],
        /* gluten 台灣通稱「麩質」（谷膠 為大陸直譯形；與 i18n_utils._TRAD_FINAL_FIXES 同步） */
        ['谷膠', '麩質'],
        /* 「慾望」「匯報」（與 i18n_utils._CONTEXT_FIXES 同步） */
        ['欲望', '慾望'], ['彙報', '匯報'],
        /* 2026-12-23／2026-12-25 裁定：佛典用字（嗔→瞋／罣礙）——
         * 與 i18n_utils._TRAD_FINAL_FIXES 同步；佛經段落（sutra-text）另由
         * books2ebook 建置期掃換 嗔→瞋（同一規則的保險） */
        ['嗔', '瞋'], ['掛礙', '罣礙'],
        /* 2026-12-27 使用者裁定：困囧→困窘（非睡意義；須在 fixKun 之前，
         * 否則會被當睡意轉成睏；與 i18n_utils._CONTEXT_FIXES 同步） */
        ['困囧', '困窘'],
        /* 2026-12-23 第五輪 MOE（與 i18n_utils._TRAD_FINAL_FIXES 同步） */
        ['熒幕', '螢幕'], ['一顆樹', '一棵樹'], ['靈簽', '靈籤'],
        ['份量', '分量'], ['借由', '藉由'], ['借著', '藉著'],
        ['煙癮', '菸癮'], ['戒了煙', '戒了菸'],
        ['几個', '幾個'], ['几劫', '幾劫'], ['几十倍', '幾十倍'],
        /* 距離義反向：几十里誤轉成「幾十裡」（音爆能幾十里遠） */
        ['幾十裡', '幾十里'],
        ['0 余天', '0 餘天'], ['個余月', '個餘月'],
        /* 「里」inside 義漏轉（公里／斯里蘭卡／亞里士多德等保留，見 i18n_utils） */
        ['楞嚴經》里', '楞嚴經》裡'], ['東西里', '東西裡'], ['海里', '海裡'],
        ['碗里', '碗裡'], ['福德里', '福德裡'], ['階段里', '階段裡'],
        ['線路里', '線路裡'], ['命運里', '命運裡'], ['命數里', '命數裡'],
        ['七七里', '七七裡'], ['星球里', '星球裡'], ['蓮華里', '蓮華裡'],
        ['環境里', '環境裡'], ['大米里', '大米裡'], ['信用卡里', '信用卡裡'],
        ['嘴巴里', '嘴巴裡'], ['遊戲里', '遊戲裡'], ['體系里', '體系裡'],
        ['光子層里', '光子層裡'], ['三禪里', '三禪裡'], ['疏里', '疏裡'],
        ['境界里', '境界裡'], ['佛法里', '佛法裡'], ['儀軌里', '儀軌裡'],
        ['功德里', '功德裡'], ['平臺里', '平臺裡'],
        ['坐禪一里', '坐禪一裡'], ['里邊', '裡邊'], ['里面', '裡面'],
        /* 「喂」台灣正體作「餵」（與 i18n_utils.variant_char_map 同步） */
        ['喂', '餵'],
    ];
    function fixPhrases(text) {
        for (var i = 0; i < PHRASE_FIXES.length; i++) {
            if (text.indexOf(PHRASE_FIXES[i][0]) !== -1) {
                text = text.split(PHRASE_FIXES[i][0]).join(PHRASE_FIXES[i][1]);
            }
        }
        return text;
    }
    /* ---------- 台灣慣用詞字典「劫持」保護（與 i18n_utils._PHRASE_PROTECT 同源，
     * 兩份必須同步維護） ----------
     * OpenCC cn→tw（＝Python 的 s2twp）的 TWPhrasesIT 詞典會把一般語義的
     * 常用詞整詞換成 IT 術語／專名：对象→物件、循环→迴圈、万象→永珍
     * （永珍＝寮國首都）、奔驰→賓士、呼出→撥出、自性能→自效能……
     * 一般頁面（繁體手寫 chrome＋簡體故事原稿）在轉換前先把這些詞換成
     * PUA 哨兵（OpenCC 不轉換私用區字元），轉換後還原成台灣正體形式。
     * 每筆 [輸入形式, 輸出形式]——簡繁兩種輸入形式各一筆（root 頁面多為
     * 繁體寫成，cn→tw 對繁體輸入一樣會套用 TWPhrasesIT）。 */
    var PHRASE_PROTECT = [
        ['对象', '對象'], ['對象', '對象'], ['对像', '對象'], ['對像', '對象'],
        ['循环', '循環'], ['循環', '循環'],
        ['万象', '萬象'], ['萬象', '萬象'],
        ['奔驰', '奔馳'], ['奔馳', '奔馳'],
        ['发布', '發布'], ['發布', '發布'], ['發佈', '發布'],
        ['呼出', '呼出'], ['信道', '信道'],
        ['任务', '任務'], ['任務', '任務'],
        ['性能', '性能'],
        ['指针', '指針'], ['指針', '指針'],
        ['调用', '調用'], ['調用', '調用'],
        ['调度', '調度'], ['調度', '調度'],
        ['调回', '調回'], ['調回', '調回'],
        ['集成', '集成'],
        ['抛出', '拋出'], ['拋出', '拋出'],
        ['溢出', '溢出'], ['局部', '局部'],
        ['镜像', '鏡像'], ['鏡像', '鏡像'],
        ['映射', '映射'],
        ['范式', '範式'], ['範式', '範式'],
        ['仿真', '仿真'], ['元音', '元音'],
        ['性价比', '性價比'], ['性價比', '性價比'],
        ['持久', '持久'], ['程序', '程序'],
        ['进程', '進程'], ['進程', '進程'],
        ['运行', '運行'], ['運行', '運行'],
        ['连接', '連接'], ['連接', '連接'],
        ['支持', '支持'],
        ['高级', '高級'], ['高級', '高級'],
        ['激活', '激活'],
        ['扩展', '擴展'], ['擴展', '擴展'],
        ['刷新', '刷新'],
        ['社区', '社區'], ['社區', '社區'],
        ['图像', '圖像'], ['圖像', '圖像'],
        ['实例', '實例'], ['實例', '實例'],
        ['脚本', '腳本'], ['腳本', '腳本'],
        ['导入', '導入'], ['導入', '導入'],
        ['分区', '分區'], ['分區', '分區'],
        ['周围', '周圍'], ['周圍', '周圍'],
        /* 反向：OpenCC cn→tw 會把「用户／用戶」換成台灣慣用詞「使用者」；
         * 「用戶」在繁體（港台）語境早已通用，無須改成「使用者」
         * （與 i18n_utils._PHRASE_PROTECT 同步）。 */
        ['用户', '用戶'], ['用戶', '用戶'],
        /* 台灣慣用詞字典（TWPhrases）改寫 → 維持原用詞（2026-11 使用者指示）：
         * 繁體版一律保留來源原用詞（信息、概率、網絡、視頻、軟件、添加、查看…），
         * 例外五個詞維持台灣用語：老撾→寮國、硅→矽、新西蘭→紐西蘭、納米→奈米、
         * 津巴布韋→辛巴威。
         * 每筆 [簡體來源形, 一般繁體] ＋ [繁體輸入形, 一般繁體]。 */
        ['人工智能', '人工智能'], ['人工智能', '人工智能'],
        ['操作系统', '操作系統'], ['操作系統', '操作系統'],
        ['视频通话', '視頻通話'], ['視頻通話', '視頻通話'],
        ['互联网', '互聯網'], ['互聯網', '互聯網'],
        ['优先级', '優先級'], ['優先級', '優先級'],
        ['出租车', '出租車'], ['出租車', '出租車'],
        ['命令行', '命令行'], ['命令行', '命令行'],
        ['数据库', '數據庫'], ['數據庫', '數據庫'],
        ['方便面', '方便麵'], ['方便麵', '方便麵'],
        ['晶体管', '晶體管'], ['晶體管', '晶體管'],
        ['服务器', '服務器'], ['服務器', '服務器'],
        ['交互', '交互'], ['交互', '交互'],
        ['代码', '代碼'], ['代碼', '代碼'],
        ['优化', '優化'], ['優化', '優化'],
        ['位图', '位圖'], ['位圖', '位圖'],
        ['低级', '低級'], ['低級', '低級'],
        ['保存', '保存'], ['保存', '保存'],
        ['信号', '信號'], ['信號', '信號'],
        ['信息', '信息'], ['信息', '信息'],
        ['像素', '像素'], ['像素', '像素'],
        ['全角', '全角'], ['全角', '全角'],
        ['兼容', '兼容'], ['兼容', '兼容'],
        ['内存', '內存'], ['內存', '內存'],
        ['内核', '內核'], ['內核', '內核'],
        ['内置', '內置'], ['內置', '內置'],
        ['冰棍', '冰棍'], ['冰棍', '冰棍'],
        ['几率', '幾率'], ['幾率', '幾率'],
        ['创建', '創建'], ['創建', '創建'],
        ['前缀', '前綴'], ['前綴', '前綴'],
        ['加载', '加載'], ['加載', '加載'],
        ['博客', '博客'], ['博客', '博客'],
        ['卸载', '卸載'], ['卸載', '卸載'],
        ['参数', '參數'], ['參數', '參數'],
        ['发送', '發送'], ['發送', '發送'],
        ['变量', '變量'], ['變量', '變量'],
        ['咖喱', '咖喱'], ['咖喱', '咖喱'],
        ['回调', '回調'], ['回調', '回調'],
        ['图标', '圖標'], ['圖標', '圖標'],
        ['在线', '在線'], ['在線', '在線'],
        ['塑料', '塑料'], ['塑料', '塑料'],
        ['声明', '聲明'], ['聲明', '聲明'],
        ['奶酪', '奶酪'], ['奶酪', '奶酪'],
        ['字体', '字體'], ['字體', '字體'],
        ['字符', '字符'], ['字符', '字符'],
        ['存储', '存儲'], ['存儲', '存儲'],
        ['审核', '審覈'], ['審覈', '審覈'],
        ['宽带', '寬帶'], ['寬帶', '寬帶'],
        ['导出', '導出'], ['導出', '導出'],
        ['屏幕', '屏幕'], ['屏幕', '屏幕'],
        ['屏蔽', '屏蔽'], ['屏蔽', '屏蔽'],
        ['录像', '錄像'], ['錄像', '錄像'],
        ['截取', '截取'], ['截取', '截取'],
        ['打印', '打印'], ['打印', '打印'],
        ['打开', '打開'], ['打開', '打開'],
        ['批量', '批量'], ['批量', '批量'],
        ['接口', '接口'], ['接口', '接口'],
        ['搜索', '搜索'], ['搜索', '搜索'],
        ['数据', '數據'], ['數據', '數據'],
        ['文件', '文件'], ['文件', '文件'],
        ['文本', '文本'], ['文本', '文本'],
        ['显存', '顯存'], ['顯存', '顯存'],
        ['智能', '智能'], ['智能', '智能'],
        ['权限', '權限'], ['權限', '權限'],
        ['查找', '查找'], ['查找', '查找'],
        ['查看', '查看'], ['查看', '查看'],
        ['概率', '概率'], ['概率', '概率'],
        ['比特', '比特'], ['比特', '比特'],
        ['消息', '消息'], ['消息', '消息'],
        ['添加', '添加'], ['添加', '添加'],
        ['激光', '激光'], ['激光', '激光'],
        ['点击', '點擊'], ['點擊', '點擊'],
        ['界面', '界面'], ['界面', '界面'],
        ['登录', '登錄'], ['登錄', '登錄'],
        ['的士', '的士'], ['的士', '的士'],
        ['相册', '相冊'], ['相冊', '相冊'],
        ['短信', '短信'], ['短信', '短信'],
        ['硬件', '硬件'], ['硬件', '硬件'],
        ['硬盘', '硬盤'], ['硬盤', '硬盤'],
        ['窗口', '窗口'], ['窗口', '窗口'],
        ['算子', '算子'], ['算子', '算子'],
        ['算法', '算法'], ['算法', '算法'],
        ['类型', '類型'], ['類型', '類型'],
        ['粘贴', '粘貼'], ['粘貼', '粘貼'],
        ['绑定', '綁定'], ['綁定', '綁定'],
        ['编程', '編程'], ['編程', '編程'],
        ['缩进', '縮進'], ['縮進', '縮進'],
        ['网吧', '網吧'], ['網吧', '網吧'],
        ['网络', '網絡'], ['網絡', '網絡'],
        ['联系', '聯繫'], ['聯繫', '聯繫'],
        ['芯片', '芯片'], ['芯片', '芯片'],
        ['菜单', '菜單'], ['菜單', '菜單'],
        ['视频', '視頻'], ['視頻', '視頻'],
        ['设备', '設備'], ['設備', '設備'],
        ['设置', '設置'], ['設置', '設置'],
        ['词组', '詞組'], ['詞組', '詞組'],
        ['软件', '軟件'], ['軟件', '軟件'],
        ['进制', '進制'], ['進制', '進制'],
        ['远程', '遠程'], ['遠程', '遠程'],
        ['通信', '通信'], ['通信', '通信'],
        ['通过', '通過'], ['通過', '通過'],
        ['链接', '鏈接'], ['鏈接', '鏈接'],
        ['音频', '音頻'], ['音頻', '音頻'],
        ['项目', '項目'], ['項目', '項目'],
        ['高端', '高端'], ['高端', '高端'],
        ['黑客', '黑客'], ['黑客', '黑客'],
        ['默认', '默認'], ['默認', '默認'],
    ];
    function protectPhrases(text) {
        var marks = [];
        for (var i = 0; i < PHRASE_PROTECT.length; i++) {
            var s = String.fromCharCode(0xE000 + i);
            if (text.indexOf(s) !== -1) continue;  /* 來源天然含哨兵：跳過該詞 */
            if (text.indexOf(PHRASE_PROTECT[i][0]) === -1) continue;
            text = text.split(PHRASE_PROTECT[i][0]).join(s);
            marks.push(i);
        }
        return { text: text, marks: marks };
    }
    function unprotectPhrases(text, marks) {
        for (var k = 0; k < marks.length; k++) {
            var i = marks[k];
            text = text.split(String.fromCharCode(0xE000 + i)).join(PHRASE_PROTECT[i][1]);
        }
        return text;
    }
    /* 同詞二形收斂（與 i18n_utils 的 _NIAN_RECITE／_HUIXIANG_DEDICATION 同步）：
     * OpenCC 只轉部分片語，同頁「唸佛／念佛」「回向／迴向」混雜——
     * 台灣用法（教育部辭典「念佛」條）與佛門慣用（迴向文）一律統一。 */
    function fixUniformForms(text) {
        text = text.split('唸').join('念');
        text = text.split('回向').join('迴向');
        return text;
    }
    /* 阿拉伯數字＋量詞「只」漏轉（OpenCC 片語字典只收中文數詞前綴）：
     * 「2只貓貓」→「2隻貓貓」。用捕獲組而非 lookbehind（Safari < 16.4）。 */
    var DIGIT_ZHI_RE = /([0-9０-９])只(?=[貓狗雞鴨鳥兔豬牛羊魚蟲蟻鼠手腳眼])/g;
    function fixDigitZhi(text) {
        if (text.indexOf('只') === -1) return text;
        return text.replace(DIGIT_ZHI_RE, '$1隻');
    }
    function ensureConverters() {
        if (!tw2cn) tw2cn = window.OpenCC.Converter({ from: 'tw', to: 'cn' });
        if (!cn2tw) {
            var raw = window.OpenCC.Converter({ from: 'cn', to: 'tw' });
            cn2tw = function (s) {
                var prot = protectPhrases(s);
                var out = raw(prot.text);
                out = unprotectPhrases(out, prot.marks);
                out = fixOnlyZhi(out);
                out = fixDigitZhi(out);
                out = fixFaHair(out);
                out = fixHou(out);
                out = fixLi(out);
                out = fixYun(out);
                out = fixMian(out);
                out = fixGan(out);
                out = fixXian(out);
                out = fixShe(out);
                out = fixUniformForms(out);
                out = fixPhrases(out);
                return fixKun(out);
            };
        }
    }

    var SKIP_TAGS = { SCRIPT: 1, STYLE: 1, NOSCRIPT: 1, TEXTAREA: 1 };
    var origText = new WeakMap();   /* node -> original nodeValue / attr originals */
    var origAttr = new WeakMap();   /* node -> {title, placeholder, alt} */

    function captureText(node) {
        if (!origText.has(node)) origText.set(node, node.nodeValue);
        return origText.get(node);
    }
    function captureAttr(node, name) {
        var map = origAttr.get(node);
        if (!map) { map = {}; origAttr.set(node, map); }
        if (!(name in map)) map[name] = node.getAttribute(name);
        return map[name];
    }

    function convertNode(node, cv) {
        if (node.nodeType === 3) {           /* TEXT_NODE */
            /* 文字節點本身沒有 class，需看父元素：.ignore-opencc 底下的字一律保留原樣
             * （例如切換鈕上的「繁體／简体」必須永遠顯示目標語系的正確字形）。 */
            var tp = node.parentNode;
            if (tp && tp.classList && tp.classList.contains('ignore-opencc')) return;
            node.nodeValue = cv(captureText(node));
        } else if (node.nodeType === 1) {    /* ELEMENT_NODE */
            var tag = node.tagName;
            if (SKIP_TAGS[tag]) return;
            if (node.classList && node.classList.contains('ignore-opencc')) return;
            if (node.hasAttribute('title')) node.setAttribute('title', cv(captureAttr(node, 'title')));
            if (node.hasAttribute('placeholder')) node.setAttribute('placeholder', cv(captureAttr(node, 'placeholder')));
            if (node.hasAttribute('alt')) node.setAttribute('alt', cv(captureAttr(node, 'alt')));
            var kids = node.childNodes;
            for (var i = 0; i < kids.length; i++) convertNode(kids[i], cv);
        }
    }

    function currentTargetConverter() {
        return variant === 'simp' ? tw2cn : cn2tw;
    }

    /* Apply the given script everywhere. Never short-circuits: the page must
     * always be reconciled to the requested variant on load, because page
     * chrome and article body may be authored in different scripts. */
    function applyVariant(target) {
        if (target !== 'simp' && target !== 'trad') target = 'trad';
        var convert = function () {
            ensureConverters();
            stopObserver();
            convertNode(document.documentElement, target === 'simp' ? tw2cn : cn2tw);
            variant = target;
            document.documentElement.lang = target === 'simp' ? 'zh-CN' : 'zh-TW';
            startObserver();
            updateButton();
            fireReady();
            fireChange();
        };
        // Serialise conversions so a rapid click can't interleave walks.
        var prev = working;
        working = loadOpenCC().then(function () {
            if (prev) return prev.then(convert);
            return convert();
        });
        return working;
    }

    /* dynamic content (e.g. mindmap) re-converts while in target mode */
    var observerTimer = null;
    var converting = false;   /* reentrancy guard: our own writes must not re-trigger */
    function startObserver() {
        if (observer || !window.MutationObserver) return;
        observer = new MutationObserver(function (muts) {
            if (converting) return;
            var relevant = false;
            for (var i = 0; i < muts.length; i++) {
                if (muts[i].addedNodes && muts[i].addedNodes.length) { relevant = true; break; }
                if (muts[i].type === 'characterData') { relevant = true; break; }
            }
            if (!relevant) return;
            clearTimeout(observerTimer);
            observerTimer = setTimeout(function () {
                var cv = currentTargetConverter();
                converting = true;
                try {
                    for (var i = 0; i < muts.length; i++) {
                        var m = muts[i];
                        if (m.addedNodes && m.addedNodes.length) {
                            for (var j = 0; j < m.addedNodes.length; j++) {
                                var n = m.addedNodes[j];
                                /* 元素與文字節點都要轉（textContent= 會新增 TEXT_NODE） */
                                if (n.nodeType === 1 || n.nodeType === 3) convertNode(n, cv);
                            }
                        } else if (m.type === 'characterData' && m.target && m.target.nodeType === 3) {
                            var p = m.target.parentNode;
                            if (p && p.tagName && !SKIP_TAGS[p.tagName]) convertNode(m.target, cv);
                        }
                    }
                } finally {
                    converting = false;
                }
            }, 50);
        });
        observer.observe(document.body, {
            childList: true, subtree: true, characterData: true
        });
    }
    function stopObserver() {
        if (observer) { observer.disconnect(); observer = null; }
        clearTimeout(observerTimer);
    }

    /* ---------- floating toggle button ---------- */
    var BTN_ID = 'tgl-lang-toggle';
    var btnStyle = document.createElement('style');
    btnStyle.textContent =
        '#' + BTN_ID + '{position:fixed;right:18px;bottom:18px;z-index:9990;' +
        'display:inline-flex;align-items:center;gap:6px;padding:9px 16px;' +
        'border:none;border-radius:999px;cursor:pointer;font-size:14px;' +
        'font-family:inherit;line-height:1;color:#fff;' +
        'background:linear-gradient(135deg,#e978a7,#c93672);' +
        'box-shadow:0 6px 18px rgba(201,54,114,.35);transition:transform .15s ease,box-shadow .15s ease;}' +
        '#' + BTN_ID + ':hover{transform:translateY(-2px);box-shadow:0 10px 24px rgba(201,54,114,.45);}' +
        '#' + BTN_ID + ':focus-visible{outline:2px solid #a82a5d;outline-offset:2px;}';
    document.head.appendChild(btnStyle);

    var btn = null;
    function ensureButton() {
        if (btn || !document.body) return;
        btn = document.createElement('button');
        btn.id = BTN_ID;
        btn.type = 'button';
        /* 按鈕文字刻意「不」隨頁面轉換：在簡體頁面顯示繁體「繁體」，
         * 在繁體頁面顯示簡體「简体」，標示的是「按下去會切到哪一種字」。 */
        btn.className = 'ignore-opencc';
        btn.addEventListener('click', function () {
            var target = variant === 'simp' ? 'trad' : 'simp';
            pref = target; setStored(target);
            applyVariant(target).catch(function () { /* CDN failure: keep current */ });
        });
        document.body.appendChild(btn);
        updateButton();
    }
    function updateButton() {
        if (!btn) return;
        var isSimp = variant === 'simp';
        btn.textContent = isSimp ? '繁體' : '简体';
        btn.setAttribute('aria-label', isSimp ? '切換為繁體中文' : '切换为简体中文');
        btn.title = isSimp ? '切換為繁體中文' : '切换为简体中文';
    }

    /* ---------- 對外 API：供「每日精選」等自行管控轉換的區塊使用 ----------
     * 該類區塊加 class="ignore-opencc"（lang-switch 不代為轉換），改由 JS 呼叫
     * convertTW() 自行轉換，好掌握「內容已轉換才顯示」的時機。 */
    var readyHandlers = [];
    var changeHandlers = [];
    window.tgl_lang = {
        /* 目前顯示的 variant（'simp' | 'trad'） */
        getVariant: function () { return variant; },
        /* 將一份「繁體」字串轉成目前 variant；OpenCC 尚未載入時回 null */
        convertTW: function (s) {
            if (!window.OpenCC) return null;
            ensureConverters();
            return (variant === 'simp' ? tw2cn : cn2tw)(s);
        },
        /* 註冊「載入完成」「語系變更」回呼（可多次） */
        onReady: function (cb) { readyHandlers.push(cb); if (window.OpenCC) cb(); },
        onChange: function (cb) { changeHandlers.push(cb); }
    };
    function fireReady() { for (var i = 0; i < readyHandlers.length; i++) { try { readyHandlers[i](); } catch (e) {} } }
    function fireChange() { for (var i = 0; i < changeHandlers.length; i++) { try { changeHandlers[i](); } catch (e) {} } }

    function init() {
        ensureButton();
        /* Reconcile to the preferred variant in BOTH directions — a trad pref
         * must also convert (e.g. story bodies that are natively Simplified). */
        applyVariant(pref).catch(function () { /* CDN failure: keep as-authored */ });
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', init);
    } else {
        init();
    }
})();
