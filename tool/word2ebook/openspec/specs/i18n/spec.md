# Internationalization (i18n) Specification

## Purpose

The i18n domain handles conversion between simplified and traditional Chinese,
variant-character normalisation, and localisation of all UI strings used in
generated HTML pages and the client-side JavaScript.

## Requirements

### Requirement: Simplified ↔ Traditional Conversion
The system SHALL support bidirectional conversion between simplified and
traditional Chinese using the `opencc-python-reimplemented` library.

#### Scenario: Simplified to traditional
- GIVEN a simplified Chinese string
- WHEN `I18nProcessor.to_traditional` is called
- THEN the returned string SHALL be valid traditional Chinese

#### Scenario: Empty string passthrough
- GIVEN an empty string is passed to any conversion method
- WHEN the method runs
- THEN it SHALL return an empty string without raising

### Requirement: Taiwan-Standard Traditional Output
`to_traditional` SHALL output Taiwan-standard traditional Chinese (台灣正體).
The source documents are simplified Chinese, so the method SHALL normalise the
input to simplified (`t2s`, which also flattens any stray Hong-Kong /
old-style glyphs), convert to Taiwan traditional with Taiwan
regional vocabulary (`s2twp`), then
repair the inherent one-to-many mis-conversions of OpenCC's `s2twp` dictionary
(see below), apply curated context fixes, and finally apply the
variant-character/word map. The one-to-many repairs are required because both
`opencc` and `opencc-python-reimplemented` greedily segment ambiguous
simplified characters (`只`, `发`, `后`, `里`, …) and pick the wrong traditional
glyph in certain contexts.

#### Scenario: Common Taiwan glyphs are selected
- GIVEN text containing `才`, `群`, or legacy variants `纔`, `羣`, `爲`, `裏`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the output SHALL use the common Taiwan forms `才`, `群`, `為`, `裡`

#### Scenario: Taiwan regional vocabulary is selected
- GIVEN the simplified text `软件、鼠标、信息`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `軟體、滑鼠、資訊`
- AND it SHALL NOT use Hong Kong or Mainland regional vocabulary

#### Scenario: Send-message context preserves 「信息」
- GIVEN the simplified text `我也替你发信息了` (where 「信息」 means a message, not IT data)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `我也替你發信息了`
- AND general IT usage such as `获取信息` SHALL still become `獲取資訊`

#### Scenario: Over-converted "only" is corrected
- GIVEN the text `隻能` (over-converted "only can")
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `只能`

#### Scenario: Over-converted "intervene" is corrected
- GIVEN the text `幹預`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `干預`

#### Scenario: Taiwan glyph preference
- GIVEN the text `裏面`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `裡面` (Taiwan uses `裡`, not `裏`)

#### Scenario: Legitimate measure word preserved
- GIVEN the text `一隻貓` (where `隻` is a valid measure word)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL remain `一隻貓`

### Requirement: Preserve the Fixed Phrase 「倒霉」
OpenCC's character dictionary maps simplified `霉` to traditional `黴`, which
incorrectly turns the fixed phrase `倒霉` into `倒黴`. The system SHALL restore
`倒霉` after traditional conversion and SHALL apply the same correction to its
closely related fixed forms `倒大霉` and `倒霉蛋`. The correction SHALL be
phrase-specific so other context-dependent uses of `霉／黴` are not changed.

#### Scenario: 倒霉 phrase repaired
- GIVEN the simplified text `倒霉` (or `倒霉蛋`, `倒大霉`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the output SHALL use `倒霉` (or `倒霉蛋`, `倒大霉`) and SHALL NOT contain `倒黴` / `倒大黴`

### Requirement: Correct s2twp "only" Over-Conversion
The bundled `opencc-python-reimplemented` `s2twp` dictionary over-converts the
adverb `只` (only) into the measure word `隻` after certain characters
(e.g. `是只能` → `是隻能`). After the `s2twp` step `to_traditional` SHALL repair
this: a `隻` whose following character is an adverb/verb/copula follower
(`能`, `要`, `是`, `有`, `會`, …) and whose preceding character is not a
number/quantifier/quantifier-like demonstrative SHALL be converted back to `只`.
Fixed measure idioms such as `隻字`, `隻身`, `隻手`, and `船隻` SHALL remain
unchanged because their following characters are not in the follower set.

The follower set and the measure-prefix set in `utils/i18n_utils.py`
(`_ONLY_FOLLOWER` / `_MEASURE_PREFIX`) are corpus-hardened: a 2026-11 full-text
audit of `wenda2_ebook/` + `ebook/` found 17 follower characters that
`s2twp`/`s2tw` still mis-convert (`是隻立`, `隻覺得`, `隻靠`, `隻考量`,
`隻更新`, `隻授`, `隻屬於`, `別隻坐`, `隻支援`, `隻取`, `隻加入`, `隻建議`,
`隻消業`, `隻創造`, `隻打坐`, `隻向`, `隻專注`) — all SHALL be repaired. The
measure-prefix set additionally covers `多第半每另某各此` (`更多隻`, `第三隻眼`,
`半隻`, `每隻`, …); the ambiguous demonstratives `這／那／哪` SHALL stay OUT of
the measure-prefix set — they also precede the adverb `只` (`那只不過`,
`那只能回到自性`) and are resolved by the follower set instead. `lang-switch.js`
(the client-side converter used outside the ebook areas) SHALL carry the same
mirrored fix layer (same sets), and the two sets SHALL be kept in sync.

#### Scenario: Adverb after copula repaired
- GIVEN the text `就是隻能治標`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `就是只能治標`

#### Scenario: Corpus-audited over-conversions repaired
- GIVEN the texts `還是隻立一個就可以`, `別隻坐一種`, `是隻考量習氣`,
  `是隻支援了一會兒`, `是隻屬於我` (and `隻覺得`, `隻靠`, `隻更新`, `隻授`,
  `隻取`, `隻加入`, `隻建議`, `隻消業`, `隻創造`, `隻打坐`, `隻向`, `隻專注`
  variants)
- WHEN `I18nProcessor.to_traditional` is called
- THEN every `隻` SHALL be repaired to `只` (e.g. `還是只立一個就可以`,
  `別只坐一種`, `都是只考量習氣`)

#### Scenario: Measure idiom untouched
- GIVEN the text `隻字不提`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL still contain `隻字不提`

#### Scenario: Measure-word usages preserved
- GIVEN the texts `一隻手`, `那隻腳的膝蓋`, `第三隻眼`, `半隻眼睛`,
  `更多隻同一種類的螞蟻`, `每隻動物`, `書包裡伸出隻手`, and
  `去年還有隻一歲多的`
- WHEN `I18nProcessor.to_traditional` is called
- THEN every `隻` SHALL remain unchanged (genuine measure word / classifier)

#### Scenario: Manual context correction for ambiguous cases
- GIVEN a phrase the general heuristic cannot resolve, such as the Zen text
  `一歸何處，那一隻能回到自性` (where `一` is the pronoun "the One", so `隻能`
  should be `只能`, yet `一` is normally a measure-word prefix)
- WHEN `I18nProcessor.to_traditional` is called
- THEN a curated context-fix map SHALL correct it to `那一只能回到自性`,
  while genuine measure-word usage such as `這一隻能飛` SHALL remain unchanged

### Requirement: Correct s2twp "emit/hair" (發/髮) Over-Conversion
Simplified `发` maps to both `發` (emit/issue) and `髮` (hair). `s2twp`
over-converts `發` into `髮` after characters that collocate with hair
(e.g. `亂发愿` is read as `亂髮`+`願`; `眾生发願` as `生髮`+…). After `s2twp`,
`to_traditional` SHALL convert a `髮` back to `發` when its following character
is an emit/issue follower (`願`, `現`, `生`, `出`, `音`, `揮`, `作`, `展`, …),
OR when its preceding character is not a hair modifier (`頭`, `白`, `脫`, `長`,
`理`, `染`, …) and its following character is not a hair noun (`際`, `型`, `絲`,
…). Genuine hair words (`頭髮`, `白髮`, `髮際線`, `脫髮`, `理髮`) SHALL be kept.

#### Scenario: Emit over-converted to hair is repaired
- GIVEN the simplified text `不要乱发愿` (and `众生发愿`, `舌头发生`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `不要亂發願` (and `眾生發願`, `舌頭發生`)

#### Scenario: Genuine hair word preserved
- GIVEN the simplified text `头发的颜色` (and `白发变黑`, `发际线`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `頭髮的顏色` (and `白髮變黑`, `髮際線`)

### Requirement: Correct s2twp "after/queen" (後/后) Under-Conversion
Simplified `后` maps to both `後` (after) and `后` (queen/empress). `s2twp`
leaves `后` unconverted in `天后`, `東西后`, `父母后`, `聊天后` etc. where it
means "after". After `s2twp`, `to_traditional` SHALL convert `后` to `後` unless
its preceding character is a queen modifier (`皇`, `太`, `呂`, `武`, `蟻`, `王`,
…) or its following character is a queen noun (`宮`, `娘`, `妃`, `土`, …), so
that `皇后`, `太后`, `呂后`, `蟻后`, `天后宮`, `后土` are preserved. The char
`裔` SHALL stay OUT of the queen-noun set: `大梵天后裔` means
`大梵天＋後裔` (descendants of Brahmā; Taiwan standard writes `後裔`), not
`天后＋裔` — and standalone `后裔` is converted to `後裔` by the OpenCC phrase
dictionary anyway.

#### Scenario: "after" under-conversion repaired
- GIVEN the simplified text `49天后再看看` (and `吃了东西后盘腿`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `49天後再看看` (and `吃了東西後盤腿`)

#### Scenario: Queen word preserved
- GIVEN the simplified text `慈禧太后` (and `娶一个皇后`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL contain `太后` (and `皇后`)

#### Scenario: 后裔 descendants repaired
- GIVEN the simplified text `梵志是大梵天后裔`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `梵志是大梵天後裔`

### Requirement: Correct s2twp "inside" (裡/里) Under-Conversion
Simplified `里` maps to both `裡` (inside) and `里` (li/mile/village/translit).
`s2twp` converts `這裡`/`心裡` correctly but leaves `里` after certain phrases
(`劇本里`, `知道里面`, `六道里`, `視角里`, `輪迴里`, `相里`, `梅里`,
`记忆包里`). After `s2twp`, `to_traditional` SHALL convert `里` to `裡` when
preceded by an inside-context character (`本`, `道`, `會`, `角`, `方`, `場`,
`子`, `迴`, `穴`, `識`, `經`, `向`, `梅`, `相`, `包`). Distance/transliteration
words (`公里`, `千里`, `鄰里`, `斯里蘭卡`) SHALL be preserved because their
preceding character is not in that set.

#### Scenario: "inside" under-conversion repaired
- GIVEN the simplified text `剧本里写的` (and `六道里`, `我知道里面有鬼`,
  `在相里产生的分别`, `如果是从梅里生的`, `书包里`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `劇本裡寫的` (and `六道裡`, `我知道裡面有鬼`,
  `在相裡產生的分別`, `如果是從梅裡生的`, `書包裡`)

#### Scenario: Distance/transliteration "li" preserved
- GIVEN the simplified text `公里` (and `斯里兰卡`, `邻里`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `公里` (and `斯里蘭卡`, `鄰里`)

### Requirement: Correct t2s→s2t Round-Trip "say" (云/雲) Over-Conversion
Simplified `云` covers both `云` (say; `師云`, `示眾云`) and `雲` (cloud). When
the source is already Traditional (`師云`), `t2s` collapses it to `师云` and
`s2t` restores it as `師雲`. After the pipeline, `to_traditional` SHALL convert
`雲` back to `云` when immediately followed by a full- or half-width colon
(`雲：`/`雲:`), which marks a classical quotation. `云何`, `云爾`, `云云`,
`人云亦云` are handled by the OpenCC phrase dictionary. Genuine `雲` usage
(`雲朵`, `雲霧`, `虛雲和尚`, `法雲地`) never precedes a colon and SHALL be
preserved.

#### Scenario: Quotation 云 repaired
- GIVEN the simplified text `师云：“善自护念”` (and `《地藏经》云:起心动念`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `師云：“善自護念”` (and `《地藏經》云:起心動念`)

#### Scenario: Cloud 雲 preserved
- GIVEN the simplified text `白云` (and `虚云和尚`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `白雲` (and `虛雲和尚`)

### Requirement: Correct s2t "face" (面/麵) Over-Conversion
Simplified `面` covers both `面` (face; `面容`, `面對`) and `麵` (noodles). The
`s2t` phrase dictionary mis-converts the face meaning in some phrase contexts
(`面貌和面容 → 面貌和麵容`, `和面对 → 和麵對`). After the pipeline,
`to_traditional` SHALL convert `麵` back to `面` when immediately followed by a
face-context character (`容`, `部`, `對`, `臨`, `向`, `貌`, `目`, `孔`, `色`,
`前`). Genuine noodle words (`麵條`, `麵食`, `麵包`, `泡麵`, `米麵`, `麵筋`) do
not take those characters and SHALL be preserved. The `面人` phrase hijack
(`直面人生 → 直麵人生`) is corrected at word level via the variant map, keeping
`捏麵人` (dough figurine) intact.

#### Scenario: Face meaning repaired
- GIVEN the simplified text `面貌和面容` (and `和面对未来`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `面貌和面容` (and `和面對未來`)

#### Scenario: Noodles preserved
- GIVEN the simplified text `面条` (and `泡面`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `麵條` (and `泡麵`)

### Requirement: Correct s2twp "dry/do" (乾/幹) Over-Conversion
Simplified `干` covers both `乾` (dry) and `幹` (to do). The `s2twp` phrase
dictionary carries the verb phrases (`干活`, `幹嘛`, `幹了`, `幹完` …) but
converts every `干＋的` to `乾的`, so one sentence mixes the two spellings
(`如果你乾的就是你想幹的事`). After the pipeline, `to_traditional` SHALL
convert the "to do" sense back to `幹`:

- `乾的` → `幹的`, EXCEPT the dry contexts found in the corpus — predicate
  `是乾的`, food `吃乾的` / `乾的米飯`, state `快乾的河`;
- `乾死` / `乾沒了` / `乾完了` → `幹死` / `幹沒了` / `幹完了`;
- `乾點` → `幹點` (already handled by the variant map);
- interfere sense `不可乾的` → `不可干的` (matching the existing
  `幹預 → 干預` convention).

Dry fixed words (`乾淨`, `乾脆`, `乾坐`, `乾貨`, `乾澀`, `乾枯`, `乾眼症`,
`乾嘔`, `乾巴`, `乾糧`, `乾果`, `乾屍`, `乾隆`, `乾闥婆`) SHALL remain `乾`.
The client-side mirror layer (`lang-switch.js`) SHALL apply the same rule via
`fixGan` (implemented without lookbehind, for Safari < 16.4).

#### Scenario: "To do" sense repaired
- GIVEN the simplified text `如果你干的就是你想干的事` (and `该干的事都干了`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `如果你幹的就是你想幹的事` (and `該幹的事都幹了`)

#### Scenario: Dry sense preserved
- GIVEN the simplified text `如果鼻子一直是干的` (and `吃不下主食干的米饭`,
  `不吃干的`, `妈妈在快干的河里`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `如果鼻子一直是乾的` (and `吃不下主食乾的米飯`,
  `不吃乾的`, `媽媽在快乾的河裡`)

### Requirement: Sleepy "睏" Context Correction
Simplified `困` covers both `困` (trapped/difficult) and `睏` (sleepy/drowsy).
`s2twp` always produces `困`. Where a curated phrase unambiguously means sleepy,
`to_traditional` SHALL correct it via the context-fix map, while genuine
"trapped/difficult" usage (`困難`, `被困`) SHALL remain `困`.

#### Scenario: Sleepy 困 corrected to 睏
- GIVEN the simplified text `反而你现在困才是更大的问题`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL contain `現在睏才是`

#### Scenario: Trapped 困 preserved
- GIVEN the simplified text `遇到困难`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL contain `困難`

### Requirement: Variant Character Normalisation
Before and after OpenCC conversion the system SHALL apply a variant-character
map to standardise uncommon glyphs (e.g. `衆 → 眾`, `喫 → 吃`). The same map
SHALL also correct unambiguous word-level mis-conversions where the traditional
form has only one correct spelling but `s2twp` picks the wrong one:
`制造 → 製造`, `制作 → 製作`, `製度 → 制度`, `分鍾 → 分鐘`, `復雜 → 複雜`,
`乾擾 → 干擾`, `盡量 → 儘量`, `直麵人生 → 直面人生`, and the source-OCR
`千→干` sutra terms `幹世界 → 千世界` (with `三幹大幹世界 → 三千大千世界`
replaced first, since the map applies literal replacements in insertion order).

#### Scenario: Variant character replaced
- GIVEN text containing the character `衆`
- WHEN `I18nProcessor.standardize_variant_chars` is called
- THEN the returned string SHALL contain `眾` instead

#### Scenario: Word-level mis-conversion corrected
- GIVEN the simplified text `少和人制造矛盾` (and `十几分钟`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `少和人製造矛盾` (and `十幾分鐘`)

#### Scenario: Word-level residual and OCR term corrected
- GIVEN the simplified text `更复杂` (and `因果干扰`, `会尽量帮你的`,
  `直面人生`, `小干世界`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `更複雜` (and `因果干擾`, `會儘量幫你的`,
  `直面人生`, `小千世界`)

### Requirement: Measure-Prefix Suppressed "只" Corrections
The quantifier prefixes (`一`, `多`, `第`, `半`, …) deliberately suppress the
"only" over-conversion repair so that measure-word usages (`一隻手`, `多隻`) are
preserved. When such a prefix itself follows an adverb (`最多隻能`, `差不多隻有`,
`業很多隻能`), the `隻` is unambiguously the adverb `只`, and `to_traditional`
SHALL correct those phrases via the context-fix map. Measure-word usages
(`一隻手`, `更多隻同一種類的螞蟻`) SHALL remain `隻`.

#### Scenario: Adverbial 只 after quantifier prefix repaired
- GIVEN the simplified text `最多隻能證得近行定` (and `差不多隻有過去的十六`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `最多只能證得近行定` (and `差不多只有過去的十六`)

#### Scenario: Measure-word usage preserved
- GIVEN the simplified text `一只猫` (and `更多只同一种类的蚂蚁`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `一隻貓` (and `更多隻同一種類的螞蟻`)

### Requirement: OOXML Control-Character Escape Removal
Word escapes characters that are invalid in XML — the C0 control range
(`0x00`–`0x1F`) and DEL (`0x7F`) — into literal strings of the form `_xHHHH_`
(e.g. `_x0001_`, `_x000B_`), which `python-docx` returns verbatim. These are
meaningless noise. `standardize_variant_chars` SHALL strip every such
control-character escape (replacing it with the empty string) so it appears in
neither the simplified nor traditional output. Because this runs inside
`standardize_variant_chars`, both `to_traditional` and `ensure_simplified`
inherit the behaviour. Escapes for printable characters (e.g. `_x005F_` for the
underscore itself, `_x0041_` for `A`) are outside the control range and SHALL be
preserved so genuine body text is never deleted.

#### Scenario: Control-character escape stripped
- GIVEN the text `真實不虛的希望_x0001_` (and `一行_x000B_文字`)
- WHEN `I18nProcessor.standardize_variant_chars` (or `to_traditional` /
  `ensure_simplified`) is called
- THEN the result SHALL be `真實不虛的希望` (and `一行文字`), with no `_xHHHH_`
  control-character escape remaining

#### Scenario: Printable-character escape preserved
- GIVEN the text `保留_x005F_底線`
- WHEN `I18nProcessor.standardize_variant_chars` is called
- THEN the result SHALL still contain `_x005F_`

### Requirement: Protect General-Vocabulary Words from TW-Phrase Hijacking
The s2twp profile's Taiwan-vocabulary dictionaries (TWPhrasesIT etc.) replace
whole words with IT jargon or proper nouns even in general Buddhist/Q&A prose,
producing mistranslations such as `对象→物件` (the originally reported
`視周圍所有人為自己未來要度化的物件`), `循环→迴圈`, `万象→永珍` (Vientiane!),
`奔驰→賓士` (Mercedes-Benz), `自性能→自效能` (Platform Sutra), `师强调用→師強呼叫`,
`血管连接→血管連線`, `很多任务→很多工`, `威音王…信道→通道`. A corpus audit of
`ebook/` + `wenda2_ebook/` (2026-12, every `s2tw` vs `s2twp` divergence checked
against its simplified source) confirmed that **every** occurrence of the words
in `_PHRASE_PROTECT` in this corpus carries its general sense, and Taiwan
standard written Chinese uses the same word (對象、循環、支持、連接、運行…).

`I18nProcessor.to_traditional` SHALL therefore, after the t2s normalisation
step and before the s2twp step, replace every occurrence of the protected
phrases in `_PHRASE_PROTECT` with single Private Use Area sentinel characters
(one per phrase, `\uE000` + index; OpenCC does not convert PUA characters), and
after conversion restore each sentinel to its designated Taiwan-standard form
(e.g. `对象→對象`, `对像→對象`, `循环→循環`, `性能→性能`, `周围→周圍`).
If a sentinel character already occurs in the source text, protection for that
entry SHALL be skipped (never restore into pre-existing PUA). Legitimate
Taiwan localisation of genuinely-IT vocabulary (軟體、滑鼠、資訊、伺服器、機率、
程式碼…) SHALL remain untouched, and source-faithful words the corpus genuinely
uses (物件、執行、啟用、高端→高階、連線、通道) SHALL keep converting as before.

`lang-switch.js` (client-side OpenCC-JS `cn→tw` conversion for regular pages)
SHALL mirror this protection table (with both simplified and traditional input
forms, since site chrome is authored in Traditional) plus the uniform-form and
digit-measure fixes below; the two copies MUST be kept in sync.

The table SHALL also work in the opposite direction for `用户`: the Taiwan
vocabulary dictionary would rewrite it to the Taiwan-specific `使用者`, but
`用戶` is already standard in Traditional (HK/Taiwan) prose, so `用户` (and the
traditional input form `用戶`) SHALL be preserved as `用戶`. Source text that
already reads `使用者` SHALL be left untouched (it is not derived from `用户`).

### Requirement: Keep Source Wording (No Taiwan Phrase Hijacking)

For every Taiwan-vocabulary entry of OpenCC's `TWPhrases` dictionary that
occurs in the corpus (`wenda2_ebook/` + `ebook/`), `I18nProcessor.to_traditional`
SHALL keep the source's own wording instead of rewriting it into a Taiwan or
Mainland-Chinese idiom. A corpus audit (2026-11, `s2t` vs `s2twp` diff over the
whole of `wenda2_ebook/` and `ebook/`) found 107 such rewrites, including
`信息→資訊`, `概率→機率`, `网络→網路`, `视频→影片`, `软件→軟體`,
`通过→透過`, `添加→新增`, `查看→檢視`, `权限→許可權`, `设置→設定`,
`类型→型別`, `算法→演算法`, `屏幕→螢幕`, `存储→儲存`, `文件→檔案`,
`链接→連結`, `菜单→選單`, `字体→字型`, `硅→矽` etc.

The protection SHALL be applied at the Simplified level (PUA sentinel, as with
`_PHRASE_PROTECT`) so that distinctions that only exist in Traditional script
survive: `设定` → `設定` (the master's core term 「三個初始設定」) while
`设置` → `設置`; native Traditional wording in the source (e.g. 「般若智慧」)
SHALL NOT be rewritten either.

The ONLY exceptions are five words that SHALL keep their Taiwan wording:
`老撾→寮國`, `硅→矽`, `新西兰→紐西蘭`, `纳米→奈米`, `津巴布韦→辛巴威`.

`lang-switch.js` SHALL mirror the same protection table (with both the
Simplified and the Traditional input forms); the two copies MUST be kept in
sync.

#### Scenario: Source wording preserved
- GIVEN the simplified text `添加剂` / `查一查看` / `最高权限`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `添加劑` / `查一查看` / `最高權限` (no `新增劑`,
  no `查一檢視看`, no `最高許可權`)

#### Scenario: Traditional-only distinction preserved
- GIVEN the simplified text `三个初始设定` and `三个初始设置`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the results SHALL be `三個初始設定` and `三個初始設置` respectively

#### Scenario: Five exceptions keep Taiwan wording
- GIVEN the simplified text `老挝`, `硅`, `新西兰`, `纳米`, `津巴布韦`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the results SHALL be `寮國`, `矽`, `紐西蘭`, `奈米`, `辛巴威`

#### Scenario: 用户 stays 用戶
- GIVEN the simplified text `贴吧用户_QUDy8Na` (and `用户数量达到瓶颈`)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `貼吧用戶_QUDy8Na` (and `用戶數量達到瓶頸`)

#### Scenario: Native 使用者 untouched
- GIVEN the simplified text `使用者在摇动中身心业力得到净化`
- WHEN `I18nProcessor.to_traditional` is called
- THEN the result SHALL be `使用者在搖動中身心業力得到淨化`

#### Scenario: 對象 never hijacked to 物件
- GIVEN simplified text containing `对象` in any sense (度化对象、讲授对象、找对象)
- WHEN `I18nProcessor.to_traditional` is called
- THEN the output SHALL contain `對象` and SHALL NOT contain `物件`

#### Scenario: source-typo 对像 corrected
- GIVEN the source typo `对像` (＝对象)
- WHEN `to_traditional` is called
- THEN the output SHALL be `對象`

#### Scenario: Platform-Sutra 自性能 preserved
- GIVEN `当自性能含万法是大`
- WHEN `to_traditional` is called
- THEN the output SHALL be `當自性能含萬法是大` (not 自效能)

#### Scenario: 一周围 not hijacked to 一週圍
- GIVEN `我们这一周围已经解脱的菩萨罗汉们` (一周/上週/下週 greedily match 周围)
- WHEN `to_traditional` is called
- THEN the output SHALL be `我們這一周圍已經解脫的菩薩羅漢們` (Taiwan standard is 周圍)

#### Scenario: 强调用 / 强调度人 not split
- GIVEN `师强调用鼻子吸气` and `但强调度人时不分亲疏`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `師強調用鼻子吸氣` and `但強調度人時不分親疏`

#### Scenario: legitimate TW localisation untouched
- GIVEN `软件和鼠标`, `获取信息`, `概率很高`
- WHEN `to_traditional` is called
- THEN the outputs SHALL keep `軟體和滑鼠`, `獲取資訊`, `機率很高`

#### Scenario: no PUA residue
- GIVEN text containing multiple protected phrases
- WHEN `to_traditional` is called
- THEN the output SHALL contain no character in the range `\uE000`–`\uE0FF`

### Requirement: Uniform-Form Convergence (唸→念, 回向→迴向)
OpenCC's phrase dictionaries convert only some inflections, leaving the same
word in two shapes on the same page. `to_traditional` SHALL converge, on the
traditional side, `唸` → `念` (STPhrases converts 念佛→唸佛 but not 念《地藏經》;
Taiwan MOE dictionary and CBETA use 念; the simplified source uses only 念
and t2s already normalises 唸→念) and `回向` → `迴向` (STPhrases converts only
the bare word; 大回向/小回向/回向給 stayed unconverted while 迴向文 mixed on
the same page; all 2,102 corpus occurrences are the Buddhist dedication term —
no 回＋向 verb-complement usage exists in the corpus).

#### Scenario: recitation uniform
- GIVEN `合掌念佛` and `念《地藏经》`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `合掌念佛` and `念《地藏經》` with no `唸` anywhere

#### Scenario: dedication uniform
- GIVEN `做大回向和小回向，再回向给他`
- WHEN `to_traditional` is called
- THEN the output SHALL contain only `迴向` forms

### Requirement: Digit-Prefixed Measure Word 隻
OpenCC's phrase dictionaries cover Chinese-numeral measure phrases (一只猫)
but miss Arabic-numeral ones. `to_traditional` SHALL convert `只` to `隻` when
preceded by an Arabic/full-width digit and followed by an animal or body-part
noun (貓狗雞鴨鳥兔豬牛羊魚蟲蟻鼠手腳眼), e.g. `2只猫猫` → `2隻貓貓`.

#### Scenario: digit measure word converted
- GIVEN `我学佛是因为2只猫猫才学的`
- WHEN `to_traditional` is called
- THEN the output SHALL be `我學佛是因為2隻貓貓才學的`

### Requirement: Manual Context Corrections for Ambiguous Cases
`_CONTEXT_FIXES` SHALL include corpus-audited manual corrections where the
generic rules cannot decide: `威音王后→威音王後` (威音王 is a Buddha's name;
威音王前/後 are Chan-school terms for before/after, not queen; the 后→後 rule
is suppressed by the 皇/王 prefix) and `的頭發過去→的頭髮過去` (然燈佛 story
「踩著自己的頭髮過去」 — OpenCC greedily mis-matches this one 头发 as 頭＋發).
It SHALL also include the 2026-12 corpus-audited Buddhist/variant phrase
corrections: `亦複名為→亦復名為`, `云何複名→云何復名`, `如來複說→如來復說`,
`重複悲淚→重復悲淚`, `雖複本來金→雖復本來金`, `複習彼觀→復習彼觀` (圓覺經),
relationship `女朋友/執著/神差複合→…復合` (while compound `複合因子` is kept),
`空華若覆滅→空華若復滅`, `則覆滅除→則復滅除`, `為覆在處→為復在處`,
`生已而覆滅→生已而復滅` (楞伽經偈頌), `覆原不復原→復原不復原`, `每天覆發→每天復發`, `馬上覆活→馬上復活`,
`敲一百下鍾→敲一百下鐘`, `兩個鍾以內→兩個鐘以內`, and Buddhist `惡心`
(`鹹/咸起噁心`, `噁心出佛身血`, `無漏噁心`, `無漏的噁心`,
`“不善心”是噁心`, `生起一念噁心`, `我若向修羅，噁心自調伏`, `都起了噁心`,
`傷害其他眾生的那種噁心`, `不能帶著噁心想要驅趕他們`)
while preserving modern nausea/disgust `噁心`.

`variant_char_map` SHALL also normalise the high-confidence one-simplified-to-many
traditional mis-conversions: `複次→復次`, `複仇→復仇`, `佔察→占察`,
`佈→布` (MOE standard 正體 uses 布; 佈 is treated as a variant, covering
`佈施→布施`, `遍佈→遍布`, `分佈→分布`, `公佈→公布`, `宣佈→宣布`,
`頒佈→頒布`, `廣佈→廣布`, `流佈→流布`, `佈滿→布滿`, `佈局→布局`,
`佈置→布置`, `佈景→布景`, `佈道→布道`, `開誠佈公→開誠布公`),
`心髒→心臟`, `曆史→歷史`, `曆代→歷代`, `曆經→歷經`,
`嚐試→嘗試`, `如被幹草→如被乾草`. `to_traditional` SHALL repair the classical
「咸」（all）over-conversion by changing `鹹` to `咸` when followed by the
classical follower set `是皆有言起哀作覺看物升勸所`, while leaving salt-taste
words (`鹹味／鹹淡／鹹菜／太鹹…`) unchanged.

`to_traditional` SHALL also resolve residual simplified `舍` (房舍 vs 施捨):
after s2twp conversion, `_fix_she_overconversion` SHALL change remaining verb
sense `舍` to `捨` (e.g. `舍離→捨離`, `舍壽→捨壽`, `舍報→捨報`, `舍戒→捨戒`,
`舍一得萬報→捨一得萬報`, `斷舍離→斷捨離`, `喜舍→喜捨`, `舍念清淨→捨念清淨`,
`四舍置記→四捨置記`, `極舍滅→極捨滅`, `放舍→放捨`, `舍罪→捨罪`,
`舍父逃逝→捨父逃逝`), while preserving house nouns, proper names and
mantra syllables: `舍利` (舍利子／舍利弗), `精舍`, `舍衛`, `舍宅`, `奪舍`,
`俱舍`, `拘舍離`, `盧舍那`, `毗缽舍那`, `毗婆舍那`, `舍摩他`, `耶舍`,
`迦舍`, `婆舍斯多`, `王舍` (王舍城), `舍吾`, `毗舍`, `吠舍`, `鹿子母舍`,
`無為舍`, `淫舍`, `宿舍`, `舍友`, `牛舍`, `貓舍`, `房舍`, `屋舍`, `校舍`,
`農舍`, `茅舍`, `田舍`, `鄰舍`, `旅舍`, `客舍`, `館舍`, `舍監`, `舍弟`,
`舍妹`, `舍親`, `寒舍`, `敝舍`, `魔在舍`, `魔王來住舍`, `從舍而出`,
quoted `“舍”是房子` / `稱之為“舍”`, and mantra-form `舍` (`唵啊吽舍`,
`六字大明咒加“舍”`, `加舍字`, `加個舍`, `心想舍就舍`, `舍的發音／正確讀音`).

#### Scenario: 威音王後
- GIVEN `没有什么威音王前威音王后的`
- WHEN `to_traditional` is called
- THEN the output SHALL be `沒有什麼威音王前威音王後的`

#### Scenario: 然燈佛 hair passage
- GIVEN `然灯佛踩着自己的头发过去`
- WHEN `to_traditional` is called
- THEN the output SHALL be `然燈佛踩著自己的頭髮過去`, while `总是头发胀`
        (head + swollen) keeps `頭發脹`

#### Scenario: Buddhist terms and variant corrections
- GIVEN `复次，大慧` / `地藏占察经` / `行布施` / `西藏历史` / `向心脏下命令`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `復次，大慧` / `地藏占察經` / `行布施` / `西藏歷史` /
  `向心臟下命令`, with `農曆` / `藏曆` / `佛曆` preserved

#### Scenario: classical 咸 vs salt 鹹
- GIVEN `咸是妙明` and `做菜得尝试咸淡`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `咸是妙明` and `做菜得嘗試鹹淡`

#### Scenario: 惡心 vs 噁心
- GIVEN `云何恶心出佛身血` and `看到肉恶心`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `云何惡心出佛身血` and `看到肉噁心`

#### Scenario: 舍 (abandon) vs 舍 (house/name/mantra)
- GIVEN `舍离一切，舍寿往生` / `舍利弗在舍卫国精舍` / `六字真言加舍`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `捨離一切，捨壽往生` / `舍利弗在舍衛國精舍` /
  `六字真言加舍`, while `孔雀王朝覆滅` keeps `覆滅`

#### Scenario: MOE standard 布
- GIVEN `分布、遍布、公布、颁布、法布施`
- WHEN `to_traditional` is called
- THEN the outputs SHALL be `分布、遍布、公布、頒布、法布施` with no `佈`

### Requirement: Filename Conventions
Traditional Chinese variants of HTML files SHALL use the `_trad.html` suffix.
- `I18nProcessor.get_traditional_filename("01.html")` → `"01_trad.html"`
- `I18nProcessor.get_simplified_filename("01_trad.html")` → `"01.html"`

### Requirement: UI String Localisation
All user-visible UI strings SHALL be defined in `config.yaml` under the `i18n`
key, with `simplified` and `traditional` sub-keys for each string.
Header navigation labels SHALL use `navigation.ebook_toc` on chapter pages
and `navigation.site_home`, `navigation.cross_ebook`, plus
`navigation.cross_qa2` on the top-level index, so the ebook total, site-home,
sibling-ebook, and new-version Q&A destinations remain unambiguous in both
variants. The cross-ebook and cross-qa2 labels SHALL appear only on the index,
not on chapter pages.

#### Scenario: i18n text retrieval
- GIVEN `config.yaml` defines `i18n.navigation.home.simplified = "首页"`
- WHEN `get_i18n_text("navigation.home", is_traditional=False)` is called
- THEN `"首页"` SHALL be returned

#### Scenario: Missing key returns default
- GIVEN a key path that does not exist in `config.yaml`
- WHEN `get_i18n_text` is called with a `default` argument
- THEN the `default` value SHALL be returned

### Requirement: Client-Side i18n
The JavaScript file `assets/js/i18n-text.js` SHALL export or define a mapping
of UI string keys to their simplified and traditional values, mirroring
`config.yaml`. The helper `getI18nText(key, isTraditional, fallback, params)`
SHALL resolve strings from this mapping. Search scope labels
(`search.scope_label`, `search.scope_question`, `search.scope_answer`,
`search.scope_both`) SHALL appear in both `config.yaml` and `i18n-text.js`,
and the index template SHALL inject them into the scope control buttons.

### Requirement: SEO Description Placeholders
The i18n keys `seo.chapter_description` and `seo.index_description` SHALL support
the placeholders `{title}` (cleaned chapter title), `{qa_count}` (問答數) and
`{chapter_count}` (章節數). These values SHALL be computed at build time by the
HTML generator and substituted via `HTMLGenerator._format_seo_text`.

The configuration SHALL NOT hard-code content counts (e.g. `9,241 则问答`): a
hard-coded number silently goes stale when chapters change, and the search
snippet then contradicts the page. Unknown placeholders SHALL be left as-is
rather than raising a `KeyError`.

#### Scenario: Counts are substituted at build time
- GIVEN `seo.index_description` contains `{qa_count}` and `{chapter_count}`
- WHEN index pages are generated from 12 chapters totalling 9,242 questions
- THEN the rendered description SHALL contain `9242` and `12`, and SHALL NOT
  contain the literal `{qa_count}` placeholder

### Requirement: Ensure Simplified Content in Search Index
Before writing simplified search index entries, the system SHALL call
`I18nProcessor.ensure_simplified` on each item's `title`, `content`, and
`context` to guarantee that search index content is purely simplified Chinese
regardless of the source document's original character set. To preserve the
existing simplified edition's wording, `資訊` SHALL be normalized to `信息` only
on the simplified-output path; this replacement SHALL NOT affect Taiwan
traditional output.

`ensure_simplified` SHALL NOT corrupt the simplified output through the
`s2t → t2s` round-trip: the same context fixes used for traditional output
SHALL be applied to the intermediate `s2t` result before `t2s`, so that
simplified source phrases such as `复原不复原`, `每天复发`, `马上复活`,
`空华若复灭`, `则复灭除`, `为复在处`, and `复盘之后` remain unchanged after
`ensure_simplified`. (`覆盤之後→復盤之後` is applied only inside
`ensure_simplified` because the traditional form is pending review.)

#### Scenario: round-trip preserves simplified source
- GIVEN `这个谈不上复原不复原`, `可能每天复发一次`, `马上复活`, `复盘之后`
- WHEN `ensure_simplified` is called
- THEN each result SHALL equal its input (no `覆原／覆发／覆活／覆盘`)

## Technical Notes

- Server-side: `utils/i18n_utils.py::I18nProcessor`
- Config-based strings: `utils/config_utils.py::ConfigManager.get_i18n_text`
- Client-side strings: `assets/js/i18n-text.js`
- OpenCC converters are lazy-loaded on first use to avoid startup overhead

### Requirement: 2026-12 Second-Pass Contextual Conversion Fixes (深度錯字複查)
The s2twp output SHALL additionally receive the following exact-phrase fixes
(2026-12-22 full-corpus rescan; each anchored to a unique phrase so that
`公里`／`千里`／`斯里蘭卡`／`亞里士多德`／`昆達里尼`／`卡路里`／`鄰里`／
`几筵`／`茶几` and similar legitimate forms are untouched):

- `專注于→專注於`（OpenCC 片語層在「專注于」後保留簡體「于」，同句混用）
- `几個→幾個`、`几劫→幾劫`、`几十倍→幾十倍`（數量義漏轉）
- `幾十裡→幾十里`（距離義反向：OpenCC 片語把「几十里」誤轉成「幾十裡」）
- `0 余天→0 餘天`、`個余月→個餘月`（數詞後「餘」義漏轉）
- `里` inside 義逐詞錨定：`楞嚴經》里`、`東西里`、`海里`、`碗里`、`福德里`、
  `階段里`、`線路里`、`命運里`、`命數里`、`七七里`、`星球里`、`蓮華里`、
  `環境里`、`大米里`、`信用卡里`、`嘴巴里`、`遊戲里`、`體系里`、`光子層里`、
  `三禪里`、`疏里`、`境界里`、`佛法里`、`平臺里`、`坐禪一里`、`里邊`、`里面`
  → 對應「裡」形
- variant 標準化：`喂→餵`（台灣正體；`喂` 為異體）

#### Scenario: mixed 專注於/專注于 in one sentence normalizes
- GIVEN `平时就专注于思佛`（同一講次他處作「專注於」）
- WHEN `to_traditional` is called
- THEN the output SHALL contain `專注於`

#### Scenario: distance reading of 几十里 is preserved
- GIVEN `音爆能几十里，有可能上百里`
- WHEN `to_traditional` is called
- THEN the output SHALL contain `幾十里`（不得轉成 `幾十裡`）

#### Scenario: Buddhist-quote 里 inside-forms convert but proper nouns keep 里
- GIVEN `《楞严经》里耳根圆通法门`、`就像海里的一滴水`、`斯里兰卡`、`四十公里`
- WHEN `to_traditional` is called
- THEN the quotes SHALL use `裡` and the proper nouns SHALL keep `里`

#### Scenario: 喂 normalizes to 餵
- GIVEN `给流浪动物喂食`
- WHEN `to_traditional` is called
- THEN the output SHALL contain `餵`
