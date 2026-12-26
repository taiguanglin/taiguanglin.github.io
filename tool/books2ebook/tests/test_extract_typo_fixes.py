"""extract._TYPO_LINE_FIXES（來源 PDF 印刷錯字建置期修正表）單元測試。"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from extract import apply_typo_line_fixes  # noqa: E402


def test_ziji_vs_chengyu():
    # 右腿自已掉下去 → 自己；成語「不能自已」不動
    assert apply_typo_line_fixes("右腿自已掉下去很多") == "右腿自己掉下去很多"
    assert apply_typo_line_fixes("在梦里哭的不能自已特别伤心") == "在梦里哭的不能自已特别伤心"


def test_duixiang_vs_dui_xiang():
    # 报复对像 → 对象；「对＋像我这样的人」不動
    assert apply_typo_line_fixes("这叫“报复对像存在于这个世界的执着”") == (
        "这叫“报复对象存在于这个世界的执着”"
    )
    assert apply_typo_line_fixes("对像我这样的人来说，我每天只是") == (
        "对像我这样的人来说，我每天只是"
    )


def test_jin_gang_jing_fen_name():
    assert apply_typo_line_fixes("威仪寂净分第二十九") == "威仪寂静分第二十九"


def test_lengqie_hengyan_quote_rare_chars():
    assert apply_typo_line_fixes("恶见分别习氯所熏") == "恶见分别习气所熏"
    assert apply_typo_line_fixes("是名靳陀含") == "是名斯陀含"


def test_liuzutanjing_sancan():
    assert apply_typo_line_fixes("是慧可、僧灿、道信、弘忍到惠能") == (
        "是慧可、僧璨、道信、弘忍到惠能"
    )


def test_misc_rare_chars():
    assert apply_typo_line_fixes("练青跬趴") == "练青蛙趴"
    assert apply_typo_line_fixes("知道应该根椐个人的情况") == "知道应该根椐个人的情况".replace("根椐", "根据")
    assert apply_typo_line_fixes("修练贵在每天坚持") == "修炼贵在每天坚持"
    assert apply_typo_line_fixes("感到发慌和烦燥") == "感到发慌和烦躁"
    assert apply_typo_line_fixes("徜若衣食往行都想着阿弥陀佛") == "倘若衣食住行都想着阿弥陀佛"


def test_huibao_le_wang():
    # 「了」為句末助詞，非「瞭望」（2026-12-22 使用者裁定）
    assert apply_typo_line_fixes("汇报了望您给点评下。当我注意力比") == (
        "汇报了，望您给点评下。当我注意力比"
    )


def test_round8_typo_fixes():
    # 2026-12-23 深度錯字複查（高信心）
    assert apply_typo_line_fixes("双手全十") == "双手合十"
    assert apply_typo_line_fixes("只要七十分种") == "只要七十分钟"
    assert apply_typo_line_fixes("我是以空法海师为要") == "我是以空海法师为要"
    assert apply_typo_line_fixes("忘师父开示") == "望师父开示"
    # 不忘师父說的 不受影響
    assert apply_typo_line_fixes("也不忘师父说的四句偈") == "也不忘师父说的四句偈"
    assert apply_typo_line_fixes("象蚁咬") == "像蚁咬"
    assert apply_typo_line_fixes("没知觉象打麻药") == "没知觉像打麻药"
    assert apply_typo_line_fixes("都是不佛法的本身") == "都不是佛法的本身"
    assert apply_typo_line_fixes("拿刀子桶我") == "拿刀子捅我"
    assert apply_typo_line_fixes("过一个小时候开始向前倾斜") == (
        "过一个小时之后开始向前倾斜"
    )
    assert apply_typo_line_fixes("花了不少时间和经历") == "花了不少时间和精力"
    assert apply_typo_line_fixes("上半身蹦裂、粉碎") == "上半身迸裂、粉碎"
    assert apply_typo_line_fixes("汗毛激竖") == "汗毛直竖"
    assert apply_typo_line_fixes("拿来实用，与杀有何区别") == "拿来食用，与杀有何区别"
    assert apply_typo_line_fixes("留不留都无所畏") == "留不留都无所谓"
    # 佛典／佛名
    assert apply_typo_line_fixes("释迦摩尼佛") == "释迦牟尼佛"
    assert apply_typo_line_fixes("舍利佛是阿罗汉") == "舍利弗是阿罗汉"
    assert apply_typo_line_fixes("离此二边乃为中道，精勤修习能至涅盘") == (
        "离此二边乃为中道，精勤修习能至涅槃"
    )
    assert apply_typo_line_fixes("《愣严经》") == "《楞严经》"
    assert apply_typo_line_fixes("《楞迦经》") == "《楞伽经》"
    assert apply_typo_line_fixes("《阿毗达摩俱舍论》") == "《阿毗达磨俱舍论》"
    # 六祖壇經「摩訶般若波羅蜜」
    assert apply_typo_line_fixes("摩诃般若般若密，最尊最上最第一") == (
        "摩诃般若波罗蜜，最尊最上最第一"
    )
    assert apply_typo_line_fixes("摩诃般若般若蜜是世界上最上") == (
        "摩诃般若波罗蜜是世界上最上"
    )
    assert apply_typo_line_fixes("所以叫般若蜜") == "所以叫波罗蜜"
    # 一般「般若」不受影響
    assert apply_typo_line_fixes("摩诃般若波罗蜜多") == "摩诃般若波罗蜜多"


def test_round9_user_rulings():
    # 2026-12-24 使用者裁定
    assert apply_typo_line_fixes("真得真得") == "真的真的"
    assert apply_typo_line_fixes("但反回来说") == "但反过来说"
    assert apply_typo_line_fixes("持肉和色戒") == "戒肉戒色"
    assert apply_typo_line_fixes("南瞻部洲") == "南赡部洲"
    assert apply_typo_line_fixes("以何以何为自") == "以何为自"
    assert apply_typo_line_fixes("时候时候") == "时候"
    assert apply_typo_line_fixes("这位师这位师父") == "这位师父"
    assert apply_typo_line_fixes("息众疑息众疑") == "息众疑"
    assert apply_typo_line_fixes("捏一肢捏一肢") == "捏一肢"
    assert apply_typo_line_fixes("缘是与众生与众生之间") == "缘是与众生之间"
    assert apply_typo_line_fixes("是识心是识心") == "是识心"
    assert apply_typo_line_fixes("归依") == "皈依"
    # 合法詞彙不受影響
    assert apply_typo_line_fixes("了了分明") == "了了分明"


def test_round10_user_rulings():
    # 2026-12-25 使用者裁定
    assert apply_typo_line_fixes("如虹挓晖，如日舒光") == "如虹拕晖，如日舒光"
    assert apply_typo_line_fixes("第四、优波毩多尊者") == "第四、优波毱多尊者"
