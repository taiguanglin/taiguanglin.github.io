"""Tests for utils/i18n_utils.py"""

import pytest
from utils.i18n_utils import I18nProcessor


@pytest.fixture
def processor():
    return I18nProcessor()


class TestI18nProcessor:
    # ---- filename helpers ----

    def test_get_traditional_filename(self, processor):
        assert processor.get_traditional_filename("01.html") == "01_trad.html"

    def test_get_simplified_filename(self, processor):
        assert processor.get_simplified_filename("01_trad.html") == "01.html"

    def test_is_traditional_filename_true(self, processor):
        assert processor.is_traditional_filename("01_trad.html") is True

    def test_is_traditional_filename_false(self, processor):
        assert processor.is_traditional_filename("01.html") is False

    # ---- variant char standardization ----

    def test_standardize_variant_chars_empty(self, processor):
        assert processor.standardize_variant_chars("") == ""

    def test_standardize_variant_chars_replaces(self, processor):
        # 衆 -> 眾
        result = processor.standardize_variant_chars("衆多")
        assert "眾" in result
        assert "衆" not in result

    def test_standardize_variant_chars_passthrough(self, processor):
        text = "沒有異體字"
        assert processor.standardize_variant_chars(text) == text

    # ---- OOXML control-char escape removal ----

    def test_standardize_strips_ooxml_control_escape(self, processor):
        # Word 殘留的控制字元轉義（_x0001_ / _x000B_）應被移除
        assert processor.standardize_variant_chars("希望_x0001_，沒有問題") == "希望，沒有問題"
        assert processor.standardize_variant_chars("一行_x000B_文字") == "一行文字"
        assert processor.standardize_variant_chars("_x001F_開頭") == "開頭"
        assert processor.standardize_variant_chars("結尾_x007F_") == "結尾"

    def test_standardize_keeps_printable_char_escape(self, processor):
        # 可列印字元的轉義（底線 _x005F_、字母 _x0041_）不在控制字元範圍，應保留
        assert "_x005F_" in processor.standardize_variant_chars("保留_x005F_底線")
        assert "_x0041_" in processor.standardize_variant_chars("保留_x0041_字母")

    def test_to_traditional_strips_ooxml_control_escape(self, processor):
        # 繁體輸出（經 to_traditional）也應移除控制字元轉義
        assert processor.to_traditional("真實不虛的希望_x0001_") == "真實不虛的希望"

    def test_ensure_simplified_strips_ooxml_control_escape(self, processor):
        # 簡體輸出（經 ensure_simplified）也應移除控制字元轉義
        assert "_x0001_" not in processor.ensure_simplified("希望_x0001_沒有問題")

    # ---- conversion (requires opencc) ----

    def test_to_traditional_returns_string(self, processor):
        result = processor.to_traditional("你好世界")
        assert isinstance(result, str)
        assert len(result) > 0

    def test_to_simplified_returns_string(self, processor):
        result = processor.to_simplified("你好世界")
        assert isinstance(result, str)

    def test_to_simplified_keeps_existing_information_wording(self, processor):
        assert processor.to_simplified("取得資訊") == "取得信息"
        assert processor.ensure_simplified("取得資訊") == "取得信息"

    def test_to_traditional_empty(self, processor):
        assert processor.to_traditional("") == ""

    # ---- Taiwan-standard traditional: fix HK / over-converted source ----

    def test_to_traditional_fixes_overconverted_zhi(self, processor):
        # 港式/過度轉換的「隻能」應修正為台灣正體「只能」
        assert processor.to_traditional("隻能") == "只能"
        assert processor.to_traditional("隻是") == "只是"

    def test_to_traditional_fixes_zhi_after_copula(self, processor):
        # s2tw 會把「是只能」誤轉成「是隻能」，需修正回「是只能」
        assert processor.to_traditional("就是隻能治標") == "就是只能治標"
        assert processor.to_traditional("還是隻有地球") == "還是只有地球"
        assert processor.to_traditional("那隻能來地球度人") == "那只能來地球度人"
        assert processor.to_traditional("他們是隻關心修行") == "他們是只關心修行"

    def test_to_traditional_context_fix_zen_one(self, processor):
        # 禪宗「那個一」語境：「那一隻能回到自性」應為「只能」（人工判斷的個案修正）
        result = processor.to_traditional("一歸何處，那一隻能回到自性當中去")
        assert "那一只能回到自性" in result
        assert "隻能" not in result

    def test_to_traditional_keeps_measure_one_can(self, processor):
        # 真正的量詞用法（這一隻能飛）不可被個案修正影響
        assert processor.to_traditional("這一隻能飛") == "這一隻能飛"

    def test_to_traditional_fixes_zhi_corpus_overconversions(self, processor):
        # 語料實測（2026-11 對 ebook/ + wenda2_ebook/ 全文盤查）s2tw/s2twp 仍會
        # 誤轉的「隻X」→「只X」——這些就是線上電子書出現的實際錯誤。
        assert processor.to_traditional("還是隻立一個就可以") == "還是只立一個就可以"
        assert processor.to_traditional("但是隻覺得那種人怎麼也救不了") == "但是只覺得那種人怎麼也救不了"
        assert processor.to_traditional("是不是隻靠心念") == "是不是只靠心念"
        assert processor.to_traditional("都是隻考量習氣") == "都是只考量習氣"
        assert processor.to_traditional("但是隻更新五十多次") == "但是只更新五十多次"
        assert processor.to_traditional("是隻授沙彌戒的") == "是只授沙彌戒的"
        assert processor.to_traditional("它是不是隻屬於我") == "它是不是只屬於我"
        assert processor.to_traditional("雙盤要換著坐，別隻坐一種") == "雙盤要換著坐，別只坐一種"
        assert processor.to_traditional("但是隻支援了一會兒") == "但是只支援了一會兒"
        assert processor.to_traditional("不是買東西就是隻取快遞") == "不是買東西就是只取快遞"
        assert processor.to_traditional("還是隻加入圓滿奉送咒") == "還是只加入圓滿奉送咒"
        assert processor.to_traditional("通常是隻建議插一根香") == "通常是只建議插一根香"
        assert processor.to_traditional("是隻消業還是跟您一樣") == "是只消業還是跟您一樣"
        assert processor.to_traditional("那就是隻創造一些物質") == "那就是只創造一些物質"
        assert processor.to_traditional("但是隻打坐兩個小時") == "但是只打坐兩個小時"
        assert processor.to_traditional("如果是隻向佛菩薩求") == "如果是只向佛菩薩求"
        assert processor.to_traditional("也是隻專注於講法") == "也是只專注於講法"
        # 簡體來源同樣要得到正確結果（轉換管線的完整路徑）
        assert processor.to_traditional("还是只立一个就可以") == "還是只立一個就可以"

    def test_to_traditional_keeps_measure_zhi_variants(self, processor):
        # 合法量詞「隻」不可被誤改（數量詞／量詞性指示詞前綴與固定詞）
        assert processor.to_traditional("一隻手") == "一隻手"
        assert processor.to_traditional("兩隻手合掌") == "兩隻手合掌"
        assert processor.to_traditional("那隻腳的膝蓋") == "那隻腳的膝蓋"
        assert processor.to_traditional("第三隻眼") == "第三隻眼"
        assert processor.to_traditional("半隻眼睛") == "半隻眼睛"
        assert processor.to_traditional("更多隻同一種類的螞蟻") == "更多隻同一種類的螞蟻"
        assert processor.to_traditional("每隻動物") == "每隻動物"
        assert processor.to_traditional("書包裡伸出隻手遞給他") == "書包裡伸出隻手遞給他"
        assert processor.to_traditional("去年還有隻一歲多的") == "去年還有隻一歲多的"
        assert "隻字不提" in processor.to_traditional("迴避、隻字不提")
        assert "隻身來到上海" in processor.to_traditional("孩子隻身來到上海")

    def test_to_traditional_keeps_zhi_idioms(self, processor):
        # 固定詞「隻字」「隻身」必須保留
        assert "隻字不提" in processor.to_traditional("迴避、隻字不提")
        assert "隻身" in processor.to_traditional("孩子隻身來到上海")

    def test_to_traditional_fixes_overconverted_gan(self, processor):
        # 「幹預」應修正為「干預」，且在前綴後也要正確
        assert processor.to_traditional("幹預") == "干預"
        assert processor.to_traditional("不能貿然去幹預") == "不能貿然去干預"
        assert processor.to_traditional("以法術去幹擾別人") == "以法術去干擾別人"

    def test_to_traditional_fixes_overconverted_chong(self, processor):
        # 「沖突」應修正為「衝突」
        assert processor.to_traditional("業和修行相沖突") == "業和修行相衝突"

    def test_to_traditional_keeps_legit_gan_chong(self, processor):
        # 真正的「幹活/幹細胞」「對沖/興沖沖」不可被誤改
        assert "幹活" in processor.to_traditional("回家幹活")
        assert "幹細胞" in processor.to_traditional("幹細胞研究")
        assert "對沖" in processor.to_traditional("用善業來對沖惡業")
        assert "興沖沖" in processor.to_traditional("興沖沖地送去")

    def test_to_traditional_uses_taiwan_li(self, processor):
        # 港式/舊式「裏」應轉成台灣正體「裡」
        assert processor.to_traditional("裏面") == "裡面"

    def test_to_traditional_preserves_measure_word_zhi(self, processor):
        # 合法量詞「隻」必須保留（不可誤改成「只」）
        assert processor.to_traditional("一隻貓") == "一隻貓"
        assert processor.to_traditional("三隻小豬") == "三隻小豬"

    def test_to_traditional_from_simplified(self, processor):
        # 簡體來源也應得到正確台灣正體
        assert processor.to_traditional("只能干预") == "只能干預"

    def test_to_traditional_uses_common_taiwan_variants(self, processor):
        assert processor.to_traditional("人才群众因为里面") == "人才群眾因為裡面"
        assert processor.to_traditional("纔羣爲裏衆") == "才群為裡眾"

    def test_to_traditional_uses_taiwan_phrases(self, processor):
        # 語料未出現的詞仍走台灣慣用詞；語料出現過的詞維持原用詞（見下方同組測試）。
        assert processor.to_traditional("软件和鼠标") == "軟件和滑鼠"
        assert processor.to_traditional("获取信息") == "獲取信息"

    def test_to_traditional_dao_mei_moe_standard(self, processor):
        # OpenCC 逐字映射會把「倒霉」寫成「倒黴」；台灣教育部標準作「倒楣」
        # （2026-12-22 使用者裁定），同詞族一併收斂。
        assert processor.to_traditional("倒霉") == "倒楣"
        assert processor.to_traditional("倒霉蛋") == "倒楣蛋"
        assert processor.to_traditional("倒大霉") == "倒大楣"
        assert processor.to_traditional("一件倒霉事") == "一件倒楣事"
        # 「發霉」依字義轉換，不受影響
        assert "發黴" in processor.to_traditional("食物发霉了")

    def test_to_traditional_gu_yong_moe_standard(self, processor):
        # 台灣教育部作「僱傭」（2026-12-22 使用者裁定）；「傭人」不動
        assert processor.to_traditional("雇佣") == "僱傭"
        assert processor.to_traditional("雇傭居家的傭人") == "僱傭居家的傭人"

    def test_to_traditional_yao_e_zi(self, processor):
        # 「么蛾子」台灣作「幺蛾子」；其他「么」不受影響（簡體頁照舊）
        assert processor.to_traditional("整么蛾子") == "整幺蛾子"
        assert processor.to_traditional("造么蛾子") == "造幺蛾子"

    # ---- 乾 / 幹 (dry vs to-do) ----

    def test_to_traditional_fixes_gan_do_context(self, processor):
        # OpenCC 把做義的「干」轉成「乾」，同一句出現兩種字：
        # 「如果你乾的就是你想幹的事」→ 台灣正體一律「幹」。
        assert processor.to_traditional(
            "如果你干的就是你想干的事"
        ) == "如果你幹的就是你想幹的事"
        assert processor.to_traditional("该干的事都干了") == "該幹的事都幹了"
        assert processor.to_traditional("他不干的事别干") == "他不幹的事別幹"
        assert processor.to_traditional("干的事情") == "幹的事情"
        assert processor.to_traditional("该干的好事没做") == "該幹的好事沒做"
        assert processor.to_traditional("干的时候") == "幹的時候"
        assert processor.to_traditional("干活的人") == "幹活的人"
        assert processor.to_traditional("干完了再继续打") == "幹完了再繼續打"
        assert processor.to_traditional("非得干死一方") == "非得幹死一方"
        assert processor.to_traditional("四千万给干没了") == "四千萬給幹沒了"
        assert processor.to_traditional("干点事") == "幹點事"
        # 「但是乾的…」「那就是乾的事…」：前字是「是」但後接實詞，仍是做義
        assert processor.to_traditional("但是干的精神上很累") == "但是幹的精神上很累"
        assert processor.to_traditional("那就是干的事最后都会回到他的身上") == "那就是幹的事最後都會回到他的身上"
        # 子句末的做義「乾的」
        assert processor.to_traditional("他们自己干的，又不是你逼着他们干的") == "他們自己幹的，又不是你逼著他們幹的"
        # OpenCC 片語字典漏轉的做義固定詞
        assert processor.to_traditional("就开始提水干活洗尿布") == "就開始提水幹活洗尿布"
        assert processor.to_traditional("希望少干没用的事") == "希望少幹沒用的事"
        assert processor.to_traditional("也别干等着，该干嘛干嘛去") == "也別幹等著，該幹嘛幹嘛去"
        assert processor.to_traditional("随便找个人都干得很好，甚至超过") == "隨便找個人都幹得很好，甚至超過"

    def test_to_traditional_keeps_dry_gan(self, processor):
        # 乾燥義的「乾」不可被改成「幹」
        assert processor.to_traditional("如果鼻子一直是干的") == "如果鼻子一直是乾的"
        assert processor.to_traditional("吃不下主食干的米饭") == "吃不下主食乾的米飯"
        assert processor.to_traditional("不吃干的") == "不吃乾的"
        assert processor.to_traditional("妈妈在快干的河里") == "媽媽在快乾的河裡"
        # 乾燥義固定詞
        assert processor.to_traditional("干净的米饭") == "乾淨的米飯"
        assert processor.to_traditional("干脆就放下") == "乾脆就放下"
        assert processor.to_traditional("干坐着") == "乾坐著"
        assert processor.to_traditional("乾隆大藏经") == "乾隆大藏經"
        assert processor.to_traditional("乾闥婆城") == "乾闥婆城"
        assert processor.to_traditional("眼睛干涩") == "眼睛乾澀"
        assert processor.to_traditional("干眼症") == "乾眼症"
        # 「乾得很」是乾燥義（「乾得好」則是做義，由上一組測試涵蓋）
        assert processor.to_traditional("嘴巴干得很，半夜起来") == "嘴巴乾得很，半夜起來"

    def test_to_traditional_keeps_gan_interfere(self, processor):
        # 「外邪不可干」是干犯義（不可侵犯），依既有慣例（幹預→干預）作「干」
        assert processor.to_traditional("外邪不可干的角度") == "外邪不可干的角度"

    # ---- 發 / 髮 (emit vs hair) ----

    def test_to_traditional_fixes_fa_over_hair(self, processor):
        # s2tw 把「發」誤轉成「髮」，需修正回「發」
        assert processor.to_traditional("不要乱发愿") == "不要亂發願"
        assert processor.to_traditional("众生发愿") == "眾生發願"
        assert processor.to_traditional("一抬头发现自己") == "一抬頭發現自己"
        assert processor.to_traditional("舌头发生变化") == "舌頭發生變化"
        assert processor.to_traditional("额头发紧") == "額頭發緊"
        assert processor.to_traditional("一直发呆") == "一直發呆"

    def test_to_traditional_keeps_real_hair(self, processor):
        # 真正的「頭髮」類詞必須保留
        assert processor.to_traditional("头发的颜色") == "頭髮的顏色"
        assert processor.to_traditional("白发变黑") == "白髮變黑"
        assert processor.to_traditional("发际线") == "髮際線"
        assert processor.to_traditional("脱发和白发问题") == "脫髮和白髮問題"
        assert processor.to_traditional("理发") == "理髮"

    # ---- 後 / 后 (after vs queen) ----

    def test_to_traditional_fixes_hou_after(self, processor):
        # s2tw 把「後」漏轉成「后」，需修正回「後」
        assert processor.to_traditional("吃了东西后盘腿") == "吃了東西後盤腿"
        assert processor.to_traditional("49天后再看看") == "49天後再看看"
        assert processor.to_traditional("上天后断开关系") == "上天後斷開關係"
        assert processor.to_traditional("聊天后出现") == "聊天後出現"

    def test_to_traditional_keeps_queen_hou(self, processor):
        # 真正的皇后／太后／呂后／蟻后必須保留「后」
        assert "皇后" in processor.to_traditional("娶一个皇后")
        assert "太后" in processor.to_traditional("慈禧太后")
        assert "吕后" not in processor.to_traditional("仿效吕后")
        assert "呂后" in processor.to_traditional("仿效吕后")
        assert "蟻后" in processor.to_traditional("蚂蚁离开蚁后")

    def test_to_traditional_fixes_houyi(self, processor):
        # 「大梵天后裔」是「大梵天＋後裔」（梵天之後代），不是「天后」＋裔；
        # 台灣正體作「後裔」，孤立「后裔」由 OpenCC 片語字典轉成「後裔」。
        assert processor.to_traditional("梵志是大梵天后裔") == "梵志是大梵天後裔"
        assert processor.to_traditional("后裔") == "後裔"

    def test_to_traditional_fixes_yun_say(self, processor):
        # 簡體「云」兼表「說」與「雲」；t2s → s2t 往返把引句「師云：」全寫成
        # 「師雲：」，需把冒號前的「雲」改回「云」
        assert processor.to_traditional("师云：") == "師云："
        assert processor.to_traditional("示众云：“") == "示眾云：“"
        assert "雲:" not in processor.to_traditional("《地藏经》云:起心动念")
        assert processor.to_traditional("《地藏经》云:起心动念") == "《地藏經》云:起心動念"
        # 真正的「雲」不受影響；「云何／云云」由片語字典轉換正確
        assert processor.to_traditional("白云") == "白雲"
        assert processor.to_traditional("虚云和尚") == "虛雲和尚"
        assert processor.to_traditional("云何") == "云何"
        assert processor.to_traditional("人云亦云") == "人云亦云"

    def test_to_traditional_fixes_mian_face(self, processor):
        # 簡體「面」兼表「臉」與「麵」；s2t 片語劫持把臉義誤轉成「麵」
        assert processor.to_traditional("面貌和面容") == "面貌和面容"
        assert processor.to_traditional("和面对未来") == "和面對未來"
        assert processor.to_traditional("直面人生") == "直面人生"
        assert processor.to_traditional("直面临人生") == "直面臨人生"
        # 真正的「麵」不受影響
        assert processor.to_traditional("面条") == "麵條"
        assert processor.to_traditional("面包") == "麵包"
        assert processor.to_traditional("泡面") == "泡麵"
        assert processor.to_traditional("米面") == "米麵"

    def test_to_traditional_fixes_jin_gan_world(self, processor):
        # 來源 OCR「千→干」：佛學術語 小千／中千／大千世界、三千大千世界
        assert processor.to_traditional("小干世界") == "小千世界"
        assert processor.to_traditional("中干世界") == "中千世界"
        assert processor.to_traditional("大干世界") == "大千世界"
        assert processor.to_traditional("三干大干世界") == "三千大千世界"
        # 真正的「幹／乾」不受影響
        assert processor.to_traditional("干杯") == "乾杯"
        assert processor.to_traditional("干净") == "乾淨"
        assert processor.to_traditional("若干") == "若干"

    def test_to_traditional_fixes_phrase_level_residuals(self, processor):
        # 「尽量」片語劫持（会尽量→會盡量）、「复杂」「干扰」字詞層級誤轉
        assert processor.to_traditional("会尽量帮你的") == "會儘量幫你的"
        assert processor.to_traditional("盡人事嘛，會盡量幫你的！") == "盡人事嘛，會儘量幫你的！"
        assert processor.to_traditional("尽力") == "盡力"
        assert processor.to_traditional("尽管") == "儘管"
        assert processor.to_traditional("更复杂") == "更複雜"
        assert processor.to_traditional("复杂") == "複雜"
        assert processor.to_traditional("恢复") == "恢復"
        assert processor.to_traditional("重复") == "重複"
        assert processor.to_traditional("因果干扰") == "因果干擾"
        assert processor.to_traditional("干扰") == "干擾"

    def test_to_traditional_fixes_measure_prefix_suppressed_zhi(self, processor):
        # 量詞前綴（一／多…）壓住「隻X→只」的語境修正；「最多隻能」等片語的
        # 「隻」一律是副詞「只」，由片語層級修正補上
        assert processor.to_traditional("最多只能算是") == "最多只能算是"
        assert processor.to_traditional("最多隻能算是") == "最多只能算是"
        assert processor.to_traditional("最多隻能證得近行定") == "最多只能證得近行定"
        assert processor.to_traditional("最多隻是消業而已") == "最多只是消業而已"
        assert processor.to_traditional("差不多隻有過去的十六") == "差不多只有過去的十六"
        assert processor.to_traditional("如果業很多隻能慢慢來消") == "如果業很多只能慢慢來消"
        assert processor.to_traditional("一隻能回到自性") == "一只能回到自性"
        # 量詞用法不受影響
        assert processor.to_traditional("一只猫") == "一隻貓"
        assert processor.to_traditional("更多只同一种类的蚂蚁") == "更多隻同一種類的螞蟻"

    # ---- 裡 / 里 (inside vs li/mile) ----

    def test_to_traditional_fixes_li_inside(self, processor):
        # s2tw 在片語後把「裡」漏轉成「里」，需修正回「裡」
        assert processor.to_traditional("剧本里写的") == "劇本裡寫的"
        assert processor.to_traditional("六道里") == "六道裡"
        assert processor.to_traditional("我知道里面有鬼") == "我知道裡面有鬼"
        assert processor.to_traditional("在他们视角里") == "在他們視角裡"
        assert processor.to_traditional("往轮回里拉") == "往輪迴裡拉"
        # 語料實測：相里／梅里／包里 都是「裡面」之意
        assert "在相裡產生" in processor.to_traditional("在相里产生的分别")
        assert "從梅裡生" in processor.to_traditional("如果是从梅里生的")
        assert processor.to_traditional("书包里") == "書包裡"
        assert "記憶包裡" in processor.to_traditional("都存在记忆包里的话")

    def test_to_traditional_keeps_real_li(self, processor):
        # 真正的距離／音譯「里」必須保留
        assert processor.to_traditional("公里") == "公里"
        assert processor.to_traditional("千里之外") == "千里之外"
        assert processor.to_traditional("斯里兰卡") == "斯里蘭卡"
        assert processor.to_traditional("邻里") == "鄰里"

    # ---- 製 / 制, 分鐘, 睏 ----

    def test_to_traditional_fixes_zhi_zhi(self, processor):
        # 製造 / 制度 的字詞層級誤轉
        assert processor.to_traditional("少和人制造矛盾") == "少和人製造矛盾"
        assert processor.to_traditional("中国制度规定") == "中國制度規定"

    def test_to_traditional_fixes_minute(self, processor):
        # 分鐘（minute）不可寫成 分鍾
        assert processor.to_traditional("十几分钟") == "十幾分鐘"

    def test_to_traditional_localizes_xinxi(self, processor):
        # 2026-11 起「信息」維持原用詞，不再改寫成台灣慣用詞「資訊」
        assert processor.to_traditional("信息很多") == "信息很多"
        assert processor.to_traditional("获取信息") == "獲取信息"
        assert processor.to_traditional("现在资讯传媒发达") == "現在資訊傳媒發達"

    def test_to_traditional_keeps_information_in_send_message_context(self, processor):
        # 此處「信息」指傳送訊息；台灣也通行「信息」，不改為 IT 義「資訊」。
        assert processor.to_traditional("我也替你发信息了") == "我也替你發信息了"
        assert processor.to_traditional("我也替你發資訊了") == "我也替你發信息了"
        # 2026-11 起台灣慣用詞字典的改寫一律維持原用詞（語料中出現的詞）。
        assert processor.to_traditional("获取信息") == "獲取信息"

    def test_to_traditional_context_fix_sleepy_kun(self, processor):
        # 「現在困才是更大的問題」的「困」是睡意「睏」（人工判斷的個案修正）
        result = processor.to_traditional("反而你现在困才是更大的问题")
        assert "現在睏才是" in result

    def test_to_traditional_keeps_trapped_kun(self, processor):
        # 真正「受困／困難」的困不可被誤改成睏
        assert "困難" in processor.to_traditional("遇到困难")
        assert "被困" in processor.to_traditional("被困住")

    def test_to_traditional_sleepy_kun_context_rule(self, processor):
        # 2026-12-27 裁定：睡意義「困」→「睏」一律轉換（含使用者明列例句）
        assert processor.to_traditional("有点困") == "有點睏"
        assert processor.to_traditional("很困但睡不着") == "很睏但睡不著"
        assert processor.to_traditional("容易发困") == "容易發睏"
        assert processor.to_traditional("困的话就睡") == "睏的話就睡"
        assert processor.to_traditional("不会困") == "不會睏"
        assert processor.to_traditional("困的不行了") == "睏的不行了"
        assert processor.to_traditional("困到眼皮睁不开") == "睏到眼皮睜不開"
        assert processor.to_traditional("困就睡") == "睏就睡"
        assert processor.to_traditional("困不困") == "睏不睏"
        assert processor.to_traditional("我一点都不困") == "我一點都不睏"
        assert processor.to_traditional("让你困、流眼泪") == "讓你睏、流眼淚"

    def test_to_traditional_keeps_non_sleep_kun_compounds(self, processor):
        # 非睡意義固定詞與受困義一律保留「困」
        for src, expected in [
            ("遇到困难", "困難"), ("很困惑", "困惑"), ("带来困扰", "困擾"),
            ("走出困境", "困境"), ("被困住", "被困住"), ("困在里边", "困在裡邊"),
            ("被围困", "被圍困"), ("经济贫困", "貧困"), ("困局", "困局"),
            ("家境顿时困囧", "家境頓時困窘"), ("困苦", "困苦"), ("困顿", "困頓"),
            ("困死在山洞", "困死在山洞"), ("大困龙", "大困龍"), ("困兽之斗", "困獸之鬥"),
            ("这问题困了我好几年了", "這問題困了我好幾年"),
            ("把另一个人困到那个地方", "把另一個人困到那個地方"),
        ]:
            assert expected in processor.to_traditional(src), (src, processor.to_traditional(src))

    def test_to_traditional_kun_conjie_context_fix(self, processor):
        assert processor.to_traditional("家境顿时困囧") == "家境頓時困窘"
        assert processor.to_traditional("困窘") == "困窘"
        assert processor.ensure_simplified("家境顿时困囧") == "家境顿时困窘"
        assert processor.ensure_simplified("困窘") == "困窘"

    def test_to_simplified_empty(self, processor):
        assert processor.to_simplified("") == ""

    def test_ensure_simplified_is_idempotent_like(self, processor):
        # Running twice should not raise
        once = processor.ensure_simplified("測試文字")
        twice = processor.ensure_simplified(once)
        assert isinstance(twice, str)

    # ---- TW-phrase hijack protection（_PHRASE_PROTECT）----

    def test_to_traditional_keeps_yonghu_not_shiyongzhe(self, processor):
        # TWPhrasesIT 會把「用户」換成台灣慣用詞「使用者」；「用戶」在繁體語境
        # 已通用，維持「用戶」（來源原本就寫「使用者」者則不動）
        assert processor.to_traditional("贴吧用户_QUDy8Na") == "貼吧用戶_QUDy8Na"
        assert processor.to_traditional("用户数量达到瓶颈") == "用戶數量達到瓶頸"
        assert processor.to_traditional("这位是代微信用户") == "這位是代微信用戶"
        assert processor.to_traditional("我们这些用户是没有办法的") == "我們這些用戶是沒有辦法的"
        assert processor.to_traditional("用户") == "用戶"
        # 繁體輸入的「用戶」也不可被改成「使用者」
        assert processor.to_traditional("用戶") == "用戶"
        # 來源本來就寫「使用者」者維持原樣（不是「用户」轉換來的）
        assert processor.to_traditional("使用者在摇动中身心业力得到净化") == \
            "使用者在搖動中身心業力得到淨化"

    def test_to_simplified_keeps_yonghu_simplified(self, processor):
        # 繁體「用戶」轉簡體仍是「用户」
        assert processor.to_simplified("用戶") == "用户"

    def test_to_traditional_keeps_original_wording(self, processor):
        # 2026-11 使用者指示：台灣慣用詞字典（TWPhrases）的改寫一律維持原用詞。
        # 代表性詞（簡體來源 → 一般繁體），不得被改成台灣／大陸慣用詞。
        cases = {
            "概率": "概率", "信息": "信息", "网络": "網絡", "视频": "視頻",
            "软件": "軟件", "音频": "音頻", "数据": "數據", "项目": "項目",
            "通过": "通過", "联系": "聯繫", "链接": "鏈接", "算法": "算法",
            "高级": "高級", "低端": "低端", "类型": "類型", "创建": "創建",
            "智能": "智能", "添加": "添加", "查看": "查看", "权限": "權限",
            "设置": "設置", "屏蔽": "屏蔽", "打开": "打開", "屏幕": "屏幕",
            "搜索": "搜索", "消息": "消息", "保存": "保存", "默认": "默認",
            "文件": "文件", "界面": "界面", "菜单": "菜單", "字体": "字體",
            "兼容": "兼容", "芯片": "芯片", "打印": "打印", "存储": "存儲",
            "互联网": "互聯網", "人工智能": "人工智能", "先进": "先進",
        }
        for src, expected in cases.items():
            assert processor.to_traditional(src) == expected, src

    def test_to_traditional_keeps_broken_word_fixes(self, processor):
        # 舊的台灣慣用詞改寫會造成斷詞／語意失真，現已維持原用詞
        assert processor.to_traditional("添加剂") == "添加劑"
        assert processor.to_traditional("食品添加剂") == "食品添加劑"
        assert processor.to_traditional("查一查看") == "查一查看"
        assert processor.to_traditional("最高权限在观音菩萨那里") == "最高權限在觀音菩薩那裡"
        assert processor.to_traditional("管理设置的机构") == "管理設置的機構"
        assert processor.to_traditional("这种情况类型") == "這種情況類型"
        assert processor.to_traditional("神算子邵康节") == "神算子邵康節"
        assert processor.to_traditional("像电波是明显存在的") == "像電波是明顯存在的"
        assert processor.to_traditional("你可以去看穴位图") == "你可以去看穴位圖"

    def test_to_traditional_keeps_setting_vs_set_pair(self, processor):
        # 簡體「设定／设置」在繁體分為「設定／設置」，不可混為一談
        assert processor.to_traditional("三个初始设定") == "三個初始設定"
        assert processor.to_traditional("三个初始设置") == "三個初始設置"

    def test_to_traditional_keeps_native_wisdom(self, processor):
        # 來源原生「智慧」（般若智慧）不是「智能」轉換而來，必須維持
        assert processor.to_traditional("般若智慧") == "般若智慧"

    def test_to_traditional_tw_locale_exceptions(self, processor):
        # 例外五個詞維持台灣用語
        assert processor.to_traditional("老挝") == "寮國"
        assert processor.to_traditional("硅") == "矽"
        assert processor.to_traditional("新西兰") == "紐西蘭"
        assert processor.to_traditional("纳米") == "奈米"
        assert processor.to_traditional("津巴布韦") == "辛巴威"

    def test_to_traditional_duixiang_not_wujian(self, processor):
        # 使用者回報的原始案件：s2twp 台灣慣用詞把「对象」整詞換成「物件」
        result = processor.to_traditional("視周圍所有人為自己未來要度化的对象")
        assert result == "視周圍所有人為自己未來要度化的對象"
        assert "物件" not in result

    def test_to_traditional_duixiang_all_senses(self, processor):
        # 度化／講授／觀照／結婚對象：全部是「對象」，絕不「物件」
        assert processor.to_traditional("禅定中要消灭的对象") == "禪定中要消滅的對象"
        assert processor.to_traditional("《圆觉经》的讲授对象是菩萨") == "《圓覺經》的講授對象是菩薩"
        assert processor.to_traditional("观照的对象") == "觀照的對象"
        assert processor.to_traditional("找对象") == "找對象"
        assert "跟對象異地" in processor.to_traditional("跟对象异地")

    def test_to_traditional_fixes_source_typo_duixiang(self, processor):
        # 來源錯字「对像」（＝对象）→ 繁體正確形式「對象」
        assert processor.to_traditional("这就叫报复对像存在") == "這就叫報復對象存在"

    def test_to_traditional_keeps_genuine_wujian(self, processor):
        # 簡體原文真的用「物件」（實物義）→ 繁體保持「物件」
        assert "老物件" in processor.to_traditional("家里有一些老物件")

    def test_to_traditional_xunhuan_not_huiquan(self, processor):
        # 循环→迴圈 是 IT 詞劫持；血液／氣血循環
        assert processor.to_traditional("第04节 血液循环") == "第04節 血液循環"
        assert "氣血循環" in processor.to_traditional("气血循环")

    def test_to_traditional_wanxiang_not_yongzhen(self, processor):
        # 万象→永珍（永珍＝寮國首都）劫持；《壇經》「萬象皆現」
        assert processor.to_traditional("忽遇风吹云散，上下俱明，万象皆现。") == \
            "忽遇風吹雲散，上下俱明，萬象皆現。"

    def test_to_traditional_benchi_not_bensi(self, processor):
        # 奔驰→賓士（車牌）劫持；《楞伽經》「愚夫執實奔馳而取」
        assert processor.to_traditional("愚夫执实奔驰而取") == "愚夫執實奔馳而取"

    def test_to_traditional_fabu_not_shichu(self, processor):
        # 发布→釋出（軟體發布）劫持；本語料是公布義
        assert processor.to_traditional("国家宗教局发布相关公告") == "國家宗教局發布相關公告"

    def test_to_traditional_huchu_not_bochu(self, processor):
        # 呼出→撥出（撥打電話）劫持；本語料是呼吸吐納
        assert processor.to_traditional("再让气自然呼出去") == "再讓氣自然呼出去"

    def test_to_traditional_xinda_stays_xindao(self, processor):
        # 「信佛还是信道」＝信＋道，不被信道→通道劫持
        assert processor.to_traditional("不管你信佛还是信道") == "不管你信佛還是信道"

    def test_to_traditional_zixingneng_stays(self, processor):
        # 「自性能」＝自性＋能（《壇經》），不被性能→效能劫持
        assert processor.to_traditional("当自性能含万法是大") == "當自性能含萬法是大"
        assert processor.to_traditional("如果自性能生起妄想") == "如果自性能生起妄想"

    def test_to_traditional_qiangdiaoyong_stays(self, processor):
        # 「强调用」＝強調＋用；「强调度人」＝強調＋度人——
        # 不被調用→呼叫、調度→排程劫持
        assert processor.to_traditional("师强调用鼻子吸气") == "師強調用鼻子吸氣"
        assert processor.to_traditional("但强调度人时不分亲疏") == "但強調度人時不分親疏"

    def test_to_traditional_zhizhen_vs_zhenjiu(self, processor):
        # 「指针灸」＝指＋針灸，不被指针→指標劫持
        assert processor.to_traditional("这种针艾指针灸、艾灸") == "這種針艾指針灸、艾灸"

    def test_to_traditional_renwu_not_gong(self, processor):
        # 多任務→多工 劫持「很多任務」→「很多工」
        assert processor.to_traditional("我做了很多任务") == "我做了很多任務"
        assert processor.to_traditional("只要完成每天的任务就行") == "只要完成每天的任務就行"

    def test_to_traditional_lianjie_not_lianxian(self, processor):
        # 血管／神經「連接」不被連接→連線劫持
        assert processor.to_traditional("心脏连接着六根大血管") == "心臟連接著六根大血管"

    def test_to_traditional_yunxing_not_zhixing(self, processor):
        # 「氣的運行」不被運行→執行劫持
        assert processor.to_traditional("保证气的运行自如") == "保證氣的運行自如"

    def test_to_traditional_zhichi_not_zhiyuan(self, processor):
        # 「家人支持學佛」 endorsement 義不被支持→支援劫持
        assert processor.to_traditional("预计家人不会支持学佛") == "預計家人不會支持學佛"

    def test_to_traditional_chengxu_stays_procedure(self, processor):
        # 「練氣的程序」＝步驟義（56×），不被程序→程式劫持
        assert processor.to_traditional("这是道家练气的程序") == "這是道家練氣的程序"
        # 「文明進程」不被進程→程序劫持
        assert processor.to_traditional("严重影响文明进程") == "嚴重影響文明進程"

    def test_to_traditional_gaoji_consistent(self, processor):
        # 高級→高階 會和未轉換的初級／中階混用；統一成「高級」
        assert processor.to_traditional("分初级、中级、高级") == "分初級、中級、高級"

    def test_to_traditional_jihuo_stays(self, processor):
        # 「激活神經系統」生物義不被激活→啟用劫持
        assert processor.to_traditional("激活神经系统") == "激活神經系統"

    def test_to_traditional_zhouwei_no_zhou_hijack(self, processor):
        # 「一周围／上周围／下周围」：一周／上週／下週 貪婪匹配劫持成「週圍」
        assert processor.to_traditional("我们这一周围已经解脱的菩萨罗汉们") == \
            "我們這一周圍已經解脫的菩薩羅漢們"
        assert processor.to_traditional("忽悠商业上周围的人") == "忽悠商業上周圍的人"
        assert processor.to_traditional("了解一下周围有什么") == "瞭解一下周圍有什麼"
        assert "週圍" not in processor.to_traditional("看周围")

    def test_to_traditional_misc_hijacks(self, processor):
        assert processor.to_traditional("元音老人") == "元音老人"          # 不→母音
        assert processor.to_traditional("把线扩展成一个面") == "把線擴展成一個面"
        assert processor.to_traditional("风灾是局部性的刷新") == "風災是局部性的刷新"
        assert "去當地的社區看看" in processor.to_traditional("去当地的社区看看")
        assert processor.to_traditional("全息图像一样") == "全息圖像一樣"
        assert "的實例" in processor.to_traditional("恶人得善终的实例")
        assert "仿真花" in processor.to_traditional("仿真花可以供佛吗")
        assert processor.to_traditional("语言学范式") == "語言學範式"
        assert processor.to_traditional("就像镜像一样重叠") == "就像鏡像一樣重疊"
        assert "匯集成" in processor.to_traditional("汇集成一个整体")
        assert "拋出去" in processor.to_traditional("把神识给抛出去")
        assert "溢出來" in processor.to_traditional("精液还会自己溢出来吗")
        assert "分區域" in processor.to_traditional("要分区域呢")
        assert "持久不斷" in processor.to_traditional("大愿持久不断")
        assert "性價比" in processor.to_traditional("性价比高")
        assert "調回來" in processor.to_traditional("这回调回来半个多月")

    def test_to_traditional_keeps_original_wording_for_corpus_words(self, processor):
        # 2026-11 使用者指示：台灣慣用詞字典（TWPhrases）的改寫一律維持原用詞，
        # 例外僅四個地名／單位詞（老撾→寮國、硅→矽、新西蘭→紐西蘭、納米→奈米）。
        # 語料中出現過的詞維持原用詞；語料未出現的詞仍走台灣慣用詞（滑鼠、伺服器）。
        assert processor.to_traditional("软件和鼠标") == "軟件和滑鼠"
        assert processor.to_traditional("获取信息") == "獲取信息"
        assert processor.to_traditional("概率很高") == "概率很高"
        assert processor.to_traditional("通过习气这个第一指标") == "通過習氣這個第一指標"
        assert processor.to_traditional("芯片和内存") == "芯片和內存"
        assert "服務器" in processor.to_traditional("游戏服务器")

    # ---- 同詞二形收斂（唸→念、回向→迴向）----

    def test_to_traditional_nian_uniform(self, processor):
        # STPhrases 只轉部分片語造成「唸佛／念佛」混雜 → 一律「念」
        assert "唸" not in processor.to_traditional("合掌念佛，磕下去念佛")
        assert "念《地藏經》" in processor.to_traditional("先念《地藏经》")
        assert "唸" not in processor.to_traditional("一边念佛号一边念咒")

    def test_to_traditional_huixiang_uniform(self, processor):
        # STPhrases 只轉裸詞「回向」造成「回向／迴向」混雜 → 一律「迴向」
        result = processor.to_traditional("念完做大回向和小回向，再回向给他")
        assert "迴向" in result and "回向" not in result
        assert result == "念完做大迴向和小迴向，再迴向給他"

    # ---- 其他新修正 ----

    def test_to_traditional_weiyinwang_hou(self, processor):
        # 「威音王后」＝威音王＋之後（禪宗術語），非皇后義
        result = processor.to_traditional("没有什么威音王前威音王后的")
        assert result == "沒有什麼威音王前威音王後的"

    def test_to_traditional_toufa_guoqu(self, processor):
        # 然燈佛故事「踩著自己的頭髮過去」——OpenCC 貪婪匹配失準的個案
        result = processor.to_traditional("然灯佛踩着自己的头发过去")
        assert result == "然燈佛踩著自己的頭髮過去"
        # 一般「頭髮」與「頭＋發X」不受影響
        assert processor.to_traditional("头发变白") == "頭髮變白"
        assert processor.to_traditional("总是头发胀") == "總是頭發脹"  # 頭＋發脹（正確）

    def test_to_traditional_digit_zhi_measure(self, processor):
        # 阿拉伯數字＋量詞「只」漏轉（片語字典只收中文數詞前綴）
        assert processor.to_traditional("我学佛是因为2只猫猫才学的") == "我學佛是因為2隻貓貓才學的"
        assert processor.to_traditional("一只猫") == "一隻貓"  # 既有行為不變

    def test_protect_phrases_pua_passthrough(self, processor):
        # 保護／還原機制：哨兵必須完整還原，不得殘留 PUA 字元
        result = processor.to_traditional("对象和程序还有高级支持，周围都是循环")
        assert "\ue000" not in result
        for i in range(60):
            assert chr(0xE000 + i) not in result
        assert result == "對象和程序還有高級支持，周圍都是循環"

    # ---- 2026-12 佛學術語／一簡多繁高信心修正 ----

    def test_to_traditional_foci_buddhist_term(self, processor):
        # 「復次」（again, furthermore）不得寫成「複次」
        result = processor.to_traditional("复次，大慧！云何复名？亦复名为大哀愍者。如来复说本来。")
        assert "復次" in result and "複次" not in result
        assert "云何復名" in result
        assert "亦復名為" in result
        assert "如來復說" in result
        # 經文其餘「複」義（duplicate/compound）保留
        result = processor.to_traditional("重复悲泪，虽复本来金；先复习一下，此观不得复习彼观。")
        assert "重復悲淚" in result
        assert "雖復本來金" in result
        assert "先複習一下" in result
        assert "復習彼觀" in result

    def test_to_traditional_fu_compound_vs_reunite(self, processor):
        assert "復合" in processor.to_traditional("一定要去和女朋友复合")
        assert "執著復合" in processor.to_traditional("前夫一直很执著复合")
        assert "神差復合" in processor.to_traditional("鬼使神差复合了")
        # 複合（compound）保留
        assert processor.to_traditional("高消化负担的复合因子") == "高消化負擔的複合因子"
        assert "複雜" in processor.to_traditional("很复杂")
        assert "復仇" in processor.to_traditional("债主来复仇")

    def test_to_traditional_zhancha_bushi(self, processor):
        assert processor.to_traditional("地藏占察经") == "地藏占察經"
        assert processor.to_traditional("拜占察忏，用占察轮") == "拜占察懺，用占察輪"
        assert "佔據" in processor.to_traditional("占据")  # 佔 other meanings kept
        assert processor.to_traditional("行布施") == "行布施"
        # MOE 標準正體一律作「布」（佈為異體字）：佛學術語與一般詞皆同
        assert processor.to_traditional("法布施、财布施、无畏布施") == "法布施、財布施、無畏布施"
        assert processor.to_traditional("分布") == "分布"
        assert processor.to_traditional("遍布、分布、公布、宣布、颁布、广布、流布、布满、布局、布置、布景、布道、开诚布公") == (
            "遍布、分布、公布、宣布、頒布、廣布、流布、布滿、布局、布置、布景、布道、開誠布公"
        )

    def test_to_traditional_lishi_licai_lijing(self, processor):
        assert processor.to_traditional("西藏历史") == "西藏歷史"
        assert processor.to_traditional("中国历代") == "中國歷代"
        assert processor.to_traditional("佛历经恒沙劫") == "佛歷經恆沙劫"
        # 真正的「曆」保留
        assert processor.to_traditional("农历七月") == "農曆七月"
        assert processor.to_traditional("藏历") == "藏曆"
        assert processor.to_traditional("佛历") == "佛曆"

    def test_to_traditional_heart_organ_xinzang(self, processor):
        assert processor.to_traditional("向心脏下命令") == "向心臟下命令"
        assert processor.to_traditional("当心脏挤压血液") == "當心臟擠壓血液"
        assert processor.to_traditional("下坐后心脏发闷") == "下坐後心臟發悶"

    def test_to_traditional_zhong_minutes(self, processor):
        assert processor.to_traditional("敲一百下钟") == "敲一百下鐘"
        assert processor.to_traditional("两个钟以内") == "兩個鐘以內"
        # 鍾情／姓氏「鍾」保留
        assert processor.to_traditional("一见钟情") == "一見鍾情"
        assert processor.to_traditional("汉钟离") == "漢鍾離"
        assert processor.to_traditional("钟茂森") == "鍾茂森"

    def test_to_traditional_gancao_changshi(self, processor):
        assert processor.to_traditional("如被干草") == "如被乾草"
        result = processor.to_traditional("可以先尝试着磕头")
        assert "嘗試" in result and "嚐試" not in result
        # 品嚐義保留
        assert "品嚐" in processor.to_traditional("品尝味道")

    def test_to_traditional_fu_again_scripture(self, processor):
        assert processor.to_traditional("空华若复灭") == "空華若復滅"
        assert processor.to_traditional("则复灭除诸生死因") == "則復滅除諸生死因"
        assert processor.to_traditional("为复在处") == "為復在處"
        assert processor.to_traditional("本无而有生，生已而覆灭") == "本無而有生，生已而復滅"
        # 真正「覆滅」「覆一」保留
        assert processor.to_traditional("孔雀王朝覆灭") == "孔雀王朝覆滅"
        assert processor.to_traditional("之上复一初禅天") == "之上覆一初禪天"
        # 復原／復發／復活，且反覆發願不得改成反復
        assert processor.to_traditional("这个谈不上复原不复原") == "這個談不上復原不復原"
        assert processor.to_traditional("每天复发") == "每天復發"
        assert processor.to_traditional("马上复活") == "馬上復活"
        assert processor.to_traditional("反复发愿") == "反覆發願"

    def test_to_traditional_xian_all_vs_salty(self, processor):
        assert processor.to_traditional("咸是妙明真心中物") == "咸是妙明真心中物"
        assert processor.to_traditional("咸皆愿闻") == "咸皆願聞"
        assert processor.to_traditional("若咸觉者") == "若咸覺者"
        # 鹽味「鹹」保留
        assert processor.to_traditional("做菜得尝试咸淡") == "做菜得嘗試鹹淡"
        assert processor.to_traditional("咸菜和咸鱼，太咸了") == "鹹菜和鹹魚，太鹹了"

    def test_to_traditional_evil_mind_vs_nausea(self, processor):
        assert processor.to_traditional("云何恶心出佛身血") == "云何惡心出佛身血"
        assert processor.to_traditional("以三解脱无漏恶心") == "以三解脫無漏惡心"
        assert processor.to_traditional("这个无漏的恶心") == "這個無漏的惡心"
        assert processor.to_traditional("“不善心”是恶心") == "“不善心”是惡心"
        assert processor.to_traditional("生起一念恶心") == "生起一念惡心"
        assert processor.to_traditional("我若向修罗，恶心自调伏") == "我若向修羅，惡心自調伏"
        assert processor.to_traditional("咸起恶心") == "咸起惡心"
        assert processor.to_traditional("都起了恶心") == "都起了惡心"
        assert (
            processor.to_traditional("你念任何咒都不是以伤害其他众生的那种恶心来念")
            == "你念任何咒都不是以傷害其他眾生的那種惡心來念"
        )
        assert (
            processor.to_traditional("但是你不能带着恶心想要驱赶他们")
            == "但是你不能帶著惡心想要驅趕他們"
        )
        # 現代噁心（nausea/disgust）保留
        assert processor.to_traditional("看到肉恶心") == "看到肉噁心"
        assert processor.to_traditional("恶心、烧心") == "噁心、燒心"
        assert processor.to_traditional("脸上长痘恶心的事") == "臉上長痘噁心的事"

    def test_to_traditional_she_verb_vs_noun(self, processor):
        # 動詞義「舍」→「捨」
        assert processor.to_traditional("舍离一切，舍寿往生，舍一得万报，舍恶乐善") == (
            "捨離一切，捨壽往生，捨一得萬報，捨惡樂善"
        )
        assert processor.to_traditional("断舍离，慈悲喜舍，舍念清净，四舍置记，极舍灭") == (
            "斷捨離，慈悲喜捨，捨念清淨，四捨置記，極捨滅"
        )
        assert processor.to_traditional("心不放舍，穷子舍父逃逝，舍坚城而不攻") == (
            "心不放捨，窮子捨父逃逝，捨堅城而不攻"
        )
        assert processor.to_traditional("舍报，舍戒，舍教入禅，舍罪") == "捨報，捨戒，捨教入禪，捨罪"
        # 名相／專名保留「舍」
        assert processor.to_traditional("舍利弗在舍卫国精舍") == "舍利弗在舍衛國精舍"
        assert processor.to_traditional(
            "舍利、舍宅、夺舍、俱舍论、拘舍离、卢舍那佛、毗钵舍那、"
            "耶舍长者、迦舍、婆舍斯多、王舍城、舍吾、无为舍、吠舍、毗舍浮佛"
        ) == (
            "舍利、舍宅、奪舍、俱舍論、拘舍離、盧舍那佛、毗缽舍那、"
            "耶舍長者、迦舍、婆舍斯多、王舍城、舍吾、無為舍、吠舍、毗舍浮佛"
        )
        assert processor.to_traditional("淫舍、宿舍、舍友、牛舍、猫舍、鹿子母舍") == (
            "淫舍、宿舍、舍友、牛舍、貓舍、鹿子母舍"
        )
        assert processor.to_traditional(
            "邪迷之时魔在舍，即是魔王来住舍；如人沐发著新衣服从舍而出；"
            "称之为“舍”，“舍”是房子"
        ) == (
            "邪迷之時魔在舍，即是魔王來住舍；如人沐發著新衣服從舍而出；"
            "稱之為“舍”，“舍”是房子"
        )
        # 咒音「舍」保留
        assert processor.to_traditional(
            "念六字大明咒加“舍”，唵啊吽舍，加舍字，加个舍"
        ) == "念六字大明咒加“舍”，唵啊吽舍，加舍字，加個舍"
        assert processor.to_traditional("心想舍就舍，但舍的发音，舍正确读音") == (
            "心想舍就舍，但舍的發音，舍正確讀音"
        )

    # ---- ensure_simplified round-trip 不得污染簡體產物 ----

    def test_ensure_simplified_roundtrip_corruption(self, processor):
        # s2t 片語誤轉後 t2s 還不回來；ensure_simplified 必須保留原簡體
        assert processor.ensure_simplified("这个谈不上复原不复原") == "这个谈不上复原不复原"
        assert processor.ensure_simplified("可能每天复发一次") == "可能每天复发一次"
        assert processor.ensure_simplified("马上复活") == "马上复活"
        assert processor.ensure_simplified("复盘之后") == "复盘之后"
        assert (
            processor.ensure_simplified("空华若复灭，则复灭除，为复在处")
            == "空华若复灭，则复灭除，为复在处"
        )
        # 反覆发愿 -> t2s 可能正規化為反复，但不得變成「覆發」錯形
        assert processor.ensure_simplified("反复发愿") == "反复发愿"
        assert "覆发" not in processor.ensure_simplified("可能每天复发一次")
        # 2026-12 新規則不得污染簡體輸出：舍／佈／覆滅／惡心
        assert processor.ensure_simplified("舍离一切，舍寿往生，舍一得万报") == "舍离一切，舍寿往生，舍一得万报"
        assert processor.ensure_simplified("本无而有生，生已而复灭") == "本无而有生，生已而复灭"
        assert processor.ensure_simplified(
            "遍佈、分佈、公佈、宣佈、頒佈、廣佈、流佈、佈滿、佈局、佈置、佈景、佈道、開誠佈公"
        ) == "遍布、分布、公布、宣布、颁布、广布、流布、布满、布局、布置、布景、布道、开诚布公"
        evil_mind = processor.ensure_simplified("你念任何咒都不是以伤害其他众生的那种恶心来念")
        assert "恶心" in evil_mind and "噁心" not in evil_mind

    # ---- 2026-12-22 深度錯字複查（第二輪）----

    def test_zhuanyu_yu_fix(self, processor):
        # OpenCC 片語層在「專注于」後保留簡體「于」；同句「專注於」混用
        out = processor.to_traditional("平时就专注于思佛，专于一门")
        assert "專注於" in out and "專注于" not in out

    def test_ji_quantity_vs_ji_table(self, processor):
        # 數量義「几」漏轉；「几筵」「茶几」本義不動
        assert processor.to_traditional("可以再提高几个境界") == "可以再提高幾個境界"
        assert processor.to_traditional("效率高几十倍") == "效率高幾十倍"
        assert "几筵" in processor.to_traditional("屏帐、几筵有圆影出")
        assert "茶几" in processor.to_traditional("穿白袍在茶几前喝茶")

    def test_ji_shili_distance_reversed(self, processor):
        # OpenCC 片語把「几十里」誤轉成「幾十裡」——距離義必須是「里」
        assert processor.to_traditional("音爆能几十里，有可能上百里") == (
            "音爆能幾十里，有可能上百里"
        )

    def test_yu_remainder_fix(self, processor):
        assert processor.to_traditional("围困南汉山城40 余天") == "圍困南漢山城40 餘天"
        assert processor.to_traditional("踏碓八了个余月") == "踏碓八了個餘月"

    def test_li_inside_phrase_fixes(self, processor):
        assert processor.to_traditional("《楞严经》里耳根圆通法门") == (
            "《楞嚴經》裡耳根圓通法門"
        )
        assert "海裡" in processor.to_traditional("就像海里的一滴水")
        assert "裡邊" in processor.to_traditional("体验一下里边的生活")
        # 專名／距離／詞語保留
        keep = processor.to_traditional(
            "斯里兰卡、亚里士多德、昆达里尼、三百多卡路里、十里八乡、糊里糊涂"
        )
        for w in ("斯里蘭卡", "亞里士多德", "昆達里尼", "卡路里", "十里八鄉", "糊里糊塗"):
            assert w in keep

    def test_wei_to_wei_feed(self, processor):
        assert processor.to_traditional("割肉喂鹰，喂流浪动物") == "割肉餵鷹，餵流浪動物"
        # 簡體輸出不受 variant 正字化影響
        assert processor.ensure_simplified("割肉喂鹰") == "割肉喂鹰"

    def test_sengqiezha_roundtrip(self, processor):
        # 《僧伽吒經》：t2s 把「吒」正規化成「咤」，簡體頁須保持正典「吒」
        assert processor.ensure_simplified("读《僧伽吒经》，僧伽吒塔") == (
            "读《僧伽吒经》，僧伽吒塔"
        )
        assert "僧伽吒" in processor.to_traditional("抄《僧伽吒经》")

    def test_guanyu_post_t2s(self, processor):
        # 來源混用「关於」（於 為 t2s 不轉的字）——簡體散文一律作「关于」
        assert "关于" in processor.ensure_simplified("单盘，关於单盘就没有什么特别要求")
        assert "关於" not in processor.ensure_simplified("单盘，关於单盘")
        # 繁體版作「關於」
        assert "關於" in processor.to_traditional("关於单盘")

    # ---- 2026-12-22 第三輪 MOE 標準用字 ----

    def test_nian_sticky_char(self, processor):
        # MOE 黏著義作「黏」；簡體來源粘／黏混用，簡體版如實保留
        assert processor.to_traditional("血液越粘稠") == "血液越黏稠"
        assert processor.to_traditional("吐白色的粘液") == "吐白色的黏液"
        assert processor.to_traditional("複製粘貼") == "複製黏貼"
        assert "黏膜" in processor.to_traditional("胃粘膜受損")
        assert processor.ensure_simplified("血液越粘稠") == "血液越粘稠"
        assert processor.ensure_simplified("胃黏膜受損") == "胃黏膜受损"

    def test_zhan_occupy_vs_divination(self, processor):
        # 「占」MOE 只用於占卜義；佔據／佔有義作「佔」
        assert "佔據" in processor.to_traditional("占据了百分之八十的財富")
        assert "佔主導" in processor.to_traditional("善念占主导地位")
        assert "佔人錢財" in processor.to_traditional("幹占人錢財的事")
        assert "占察" in processor.to_traditional("地藏占察經")
        assert "占卜" in processor.to_traditional("抽籤占卜")

    def test_zhou_weekend(self, processor):
        assert processor.to_traditional("周末想玩") == "週末想玩"
        assert "周邊" in processor.to_traditional("周邊的人")

    def test_suan_body_soreness(self, processor):
        # 痠 麻脹痛義收斂；心酸／胃酸／酸酸的 情緒義不動
        assert "痠脹" in processor.to_traditional("眉心一直酸胀有些头疼")
        assert processor.to_traditional("酸酸胀胀") == "痠痠脹脹"
        assert "胃酸" in processor.to_traditional("胃酸酸度比較大")
        assert "酸酸的" in processor.to_traditional("心裡酸酸的")

    def test_tuo_jiang_zan_xiang_mi(self, processor):
        assert "託付" in processor.to_traditional("以性命相托付")
        assert "薑棗茶" in processor.to_traditional("喝姜棗茶")
        assert "姜太公" in processor.to_traditional("姜太公釣魚")
        assert "阿姜查" in processor.to_traditional("南傳大師阿姜查")
        assert "點讚" in processor.to_traditional("三千個人看到點贊")
        assert "香贊" in processor.to_traditional("早課內容一 香贊")
        assert "嚮往" in processor.to_traditional("我們所向往的死亡方式")
        assert "彌勒" in processor.to_traditional("彌勒菩薩")
        assert "瀰漫" in processor.to_traditional("風沙弥漫")

    def test_gu_jiao_gluten(self, processor):
        # gluten 台灣通稱「麩質」；谷膠 為大陸直譯形（僅繁體版替換）
        out = processor.to_traditional("它里面有谷胶这样的成分")
        assert "麩質" in out and "谷膠" not in out
        # 簡體版保留來源原形
        assert processor.ensure_simplified("它里面有谷胶这样的成分") == (
            "它里面有谷胶这样的成分"
        )

    def test_yuwang_huibao(self, processor):
        # 慾望 名詞義 MOE 作「慾」（933:7 收斂）；匯報 MOE 作「匯」
        assert "慾望" in processor.to_traditional("没有那么多的欲望")
        assert "慾望" in processor.to_traditional("有很多欲望但是实现不了")
        assert "匯報" in processor.to_traditional("跟师父汇报一下")
        # 動詞義「欲」與 彙集/彙總 不受影響
        assert "欲罷不能" in processor.to_traditional("欲罢不能")
        assert "隨心所欲" in processor.to_traditional("随心所欲")
        assert "彙集" in processor.to_traditional("汇集了")
        assert "彙總" in processor.to_traditional("汇总")
        # 簡體版如實保留
        assert processor.ensure_simplified("没有那么多的欲望") == "没有那么多的欲望"
        assert processor.ensure_simplified("跟师父汇报一下") == "跟师父汇报一下"

    def test_buddhist_zhen_gua_kun(self, processor):
        # 2026-12-23 裁定：佛典用字 貪瞋癡／罣礙；睡意義作「睏」
        assert "貪瞋痴" in processor.to_traditional("灭自己的贪嗔痴")
        assert "罣礙" in processor.to_traditional("心无挂碍")
        # 2026-12-25 裁定：佛教語境「嗔」一律作「瞋」（含一般口語嗔恨心）
        assert processor.to_traditional("嗔恨心重") == "瞋恨心重"
        assert "嗔" not in processor.to_traditional("灭自己的贪嗔痴")
        # 睏：睡意義；困難/困惑/困死 不動
        assert "犯睏" in processor.to_traditional("开车有点犯困")
        assert "睏了就睡" in processor.to_traditional("困了就睡")
        assert "睏得" in processor.to_traditional("困得醒不过来")
        assert "睏的時候" in processor.to_traditional("困的时候冥想")
        assert "很睏" in processor.to_traditional("很想睡，很困，")
        assert "困難" in processor.to_traditional("很困难")
        assert "困惑" in processor.to_traditional("很困惑")
        assert "困死" in processor.to_traditional("困死在山洞")
        # 佛典引文
        assert "一念瞋心起" in processor.to_traditional("一念嗔心起，百万业障开")
        assert "被辱不瞋難" in processor.to_traditional("被辱不嗔难")
        # 簡體版如實保留
        assert processor.ensure_simplified("灭自己的贪嗔痴") == "灭自己的贪嗔痴"
        assert processor.ensure_simplified("心无挂碍") == "心无挂碍"
        assert processor.ensure_simplified("开车有点犯困") == "开车有点犯困"

    def test_round10_user_rulings(self, processor):
        # 2026-12-25 裁定：諮決、挓暉→拕暉、毩多→毱多
        assert processor.to_traditional("谘决心疑") == "諮決心疑"
        assert processor.to_traditional("如虹拕晖") == "如虹拕暉"
        assert processor.to_traditional("优波毱多") == "優波毱多"

    def test_moe_round5(self, processor):
        # 2026-12-23 第五輪 MOE
        assert "螢幕" in processor.to_traditional("就像一个大荧幕一样")
        assert "一棵樹" in processor.to_traditional("不需要在一棵树上吊死")
        assert "靈籤" in processor.to_traditional("用观音灵签了")
        assert "分量" in processor.to_traditional("说话比较有份量")
        assert "藉由" in processor.to_traditional("想借由它灭文字妄想")
        assert "藉著" in processor.to_traditional("再借着他打通的那个劲儿")
        assert "菸癮" in processor.to_traditional("有烟瘾的人")
        assert "戒了菸" in processor.to_traditional("戒了烟之后")
        # 不受影響
        assert "借力" in processor.to_traditional("借力使力")
        assert "煙霧" in processor.to_traditional("烟雾")
        assert "份額" in processor.to_traditional("份额")
        assert "簽名" in processor.to_traditional("签名")
        assert "巔峰" in processor.to_traditional("巅峰")
        assert "顛倒" in processor.to_traditional("四種顛倒" if False else "颠倒")
        # 簡體版如實保留
        assert processor.ensure_simplified("就像一个大荧幕一样") == "就像一个大荧幕一样"
        assert processor.ensure_simplified("说话比较有份量") == "说话比较有份量"
        assert processor.ensure_simplified("想借由它灭文字妄想") == "想借由它灭文字妄想"
        assert processor.ensure_simplified("有烟瘾的人") == "有烟瘾的人"

    def test_round8_typo_fixes(self, processor):
        # 2026-12-23 深度錯字複查（wenda2_ebook 高信心）
        cases = [
            ("释迦摩尼佛", "釋迦牟尼佛", "释迦牟尼佛"),
            ("释加牟尼佛", "釋迦牟尼佛", "释迦牟尼佛"),
            ("舍利佛", "舍利弗", "舍利弗"),
            ("目建连", "目犍連", "目犍连"),
            ("罗侯罗", "羅睺羅", "罗睺罗"),
            ("鸡足山伽叶佛", "雞足山迦葉佛", "鸡足山迦叶佛"),
            ("祈请地臧王菩萨", "祈請地藏王菩薩", "祈请地藏王菩萨"),
            ("晚上历害", "晚上厲害", "晚上厉害"),
            ("优波离尊者", "優婆離尊者", "优婆离尊者"),
            ("涅盘", "涅槃", "涅槃"),
            ("愣严咒", "楞嚴咒", "楞严咒"),
            ("愣伽经", "楞伽經", "楞伽经"),
            ("《瑜珈师地论》", "《瑜伽師地論》", "《瑜伽师地论》"),
            ("修行到普萨位", "修行到菩薩位", "修行到菩萨位"),
            ("用手一指，耶稣陀罗就有孩子了", "用手一指，耶輸陀羅就有孩子了", "用手一指，耶输陀罗就有孩子了"),
        ]
        for src, trad, simp in cases:
            assert trad in processor.to_traditional(src), (src, trad)
            assert processor.ensure_simplified(src) == simp, src
        # 簡體頁殘留繁體形收尾：至於→至于
        assert processor.ensure_simplified("至於这个问题") == "至于这个问题"

    def test_round9_user_rulings(self, processor):
        # 2026-12-24 使用者裁定（簡繁兩頁同步）
        assert processor.to_traditional("他没归依，没戒肉") == "他沒皈依，沒戒肉"
        assert processor.ensure_simplified("他没归依，没戒肉") == "他没皈依，没戒肉"
        assert processor.to_traditional("吃辣椒对打做餐饮影响大吗") == (
            "吃辣椒對坐禪影響大嗎"
        )
        assert processor.ensure_simplified("吃辣椒对打做餐饮影响大吗") == (
            "吃辣椒对坐禅影响大吗"
        )
        assert processor.to_traditional("把这个都事情都算了") == (
            "把這個事情都算了"
        )
        assert processor.ensure_simplified("把这个都事情都算了") == (
            "把这个事情都算了"
        )

    def test_nanzhanbuzhou(self, processor):
        # 2026-12-24 裁定：繁體頁南瞻部洲、簡體頁南赡部洲
        for src in ("南瞻部洲", "南赡部洲", "南贍部洲"):
            assert processor.to_traditional(src) == "南瞻部洲"
            assert processor.ensure_simplified(src) == "南赡部洲"

    def test_round9_duplication(self, processor):
        # 2026-12-24 裁定：明顯口語誤重收斂；合法疊字不動
        assert processor.to_traditional("以何以何为自") == "以何為自"
        assert processor.ensure_simplified("以何以何为自") == "以何为自"
        assert processor.to_traditional("用妄想观察世界的时候时候") == (
            "用妄想觀察世界的時候"
        )
        assert processor.ensure_simplified("用妄想观察世界的时候时候") == (
            "用妄想观察世界的时候"
        )
        assert processor.ensure_simplified("有人摸是顺滑的的") == "有人摸是顺滑的"
        assert processor.to_traditional("念观世音菩萨菩萨") == "念觀世音菩薩"
        assert processor.ensure_simplified("念观世音菩萨菩萨") == "念观世音菩萨"
        # 合法疊字／詞彙保留
        assert processor.to_traditional("了了分明") == "了了分明"
        assert processor.ensure_simplified("实实在在") == "实实在在"
        assert processor.to_traditional("为目的的修行") == "為目的的修行"
