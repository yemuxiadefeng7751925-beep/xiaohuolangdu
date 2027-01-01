#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线验证纯程序切段（不启动模型、不调用网络）。"""
import json
import re
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import annotate, config, progseg, synth, textutil, tts  # noqa: E402
from app.tts import TTSError  # noqa: E402


def nlen(s: str) -> int:
    return len(re.sub(r"\s", "", s or ""))

FAILS = []


def check(name: str, cond: bool, detail: str = ""):
    if cond:
        print(f"PASS {name}")
    else:
        FAILS.append(name)
        print(f"FAIL {name} {detail}")


def expect_error(name: str, fn):
    try:
        fn()
    except progseg.SegValidationError as e:
        print(f"PASS {name} -> 拒绝：{e}")
        return
    except Exception as e:
        FAILS.append(name)
        print(f"FAIL {name} 抛了非预期异常：{type(e).__name__}: {e}")
        return
    FAILS.append(name)
    print(f"FAIL {name} 未抛校验异常")


# 1. 清洗层
raw = "\n".join([
    "第12章 夜雨",
    "作者：某某",
    "夜色沉了下来，巷子里只剩一盏灯。",
    "请收藏本站 www.example.com",
    "第 3 页",
    "上一章 目录 下一章",
    "（本章完）",
    "★★★",
    "锟斤拷锟斤拷",
    "她低声说：“你到底还想瞒我多久？”",
    "欢愉的嘺喘声",
    "正文里出现 www.example.com 的句子应只删推广片段",
])
res = progseg.clean_chapter(raw, title="第12章 夜雨")
rules = [x["rule"] for x in res["removed"]]
check("清洗-删除章首标题", "章首标题" in rules)
check("清洗-删除作者行", "作者/来源标记行" in rules)
check("清洗-删除整行推广", "推广/站点广告" in rules)
check("清洗-删除页眉页脚", rules.count("页眉页脚") >= 3, str(rules))
check("清洗-删除乱码行", rules.count("乱码行") >= 2, str(rules))
check("清洗-保留正文与对白", "夜色沉了下来" in res["text"] and "她低声说" in res["text"])
check("清洗-删除句内推广片段并保留正文", "正文里出现" in res["text"] and "www.example.com" not in res["text"])
check("清洗-明确错字表生效", "娇喘" in res["text"], res["text"])
check("清洗-记录删除内容与命中规则", all({"line", "rule", "text"} <= set(x) for x in res["removed"]))

# 2. 句子识别不改写标点
s = "他问：“你去哪儿？”她说：“不去。”然后转身走了……"
spans = progseg.sentence_spans(s)
sents = [s[a:b].strip() for a, b in spans]
check("句子识别-完整句切分", len(sents) == 3, str(sents))
check("句子识别-标点原样保留", "".join(sents) == s, repr("".join(sents)))

# 3. 切段层
p1 = "第一句。第二句也不长。"
short_text = p1 + "\n短段独立也行。\n" + "甲" * 200 + "，乙" * 0
segs = progseg.segment_text(short_text)
progseg.validate_segments(short_text, segs, allow_short_tail=True)
check("切段-自然段保留且短完整句可独立", segs[0] == p1 and segs[1] == "短段独立也行。", str(segs))
check("切段-短段无下限拒绝", all(len([c for c in x if not c.isspace()]) <= config.GPT_SEG_MAX for x in segs))

# 长句：>160 字带自然停顿
clauses = ["天空阴沉沉的", "乌云压得很低", "风从街道尽头吹过来", "卷起了地上的落叶", "行人纷纷加快了脚步",
           "店铺的招牌在风中摇晃", "发出咔哒咔哒的声响", "远处的钟楼敲响了三下", "声音沉闷而悠长",
           "在空旷的广场上回荡着", "久久没有散去"]
long_sent = "，".join(clauses * 3) + "。"
check("长句样本超过上限", len(long_sent) > 160, str(len(long_sent)))
parts = progseg.split_long_sentence(long_sent, 160, 30)
check("长句-每段不超过上限", all(len(x) <= 160 for x in parts), str([len(x) for x in parts]))
check("长句-自然停顿切点", all(x[-1] in "，。！？；：…" or x[-1] in "”’」』）)" for x in parts), str([x[-3:] for x in parts]))
progseg.validate_segments(long_sent, parts, allow_short_tail=True)
check("长句-校验通过", True)

# 无标点长句：均衡硬切
hard_src = "啊" * 365
hard_parts = progseg.split_long_sentence(hard_src, 160, 30)
lens = [len(x) for x in hard_parts]
check("硬切-段数最少", len(hard_parts) == 3, str(lens))
check("硬切-长度均衡且不超限", max(lens) <= 160 and max(lens) - min(lens) <= 1, str(lens))
progseg.validate_segments(hard_src, hard_parts, allow_short_tail=True)

# 含停顿长句但单个停顿单元超限：该单元内均衡硬切应放行（块2/2231 同类形态）
mixed = "甲" * 40 + "，" + "乙" * 180 + "，" + "丙" * 40 + "。"
mixed_parts = progseg.split_long_sentence(mixed, 160, 30)
check("混排-超限停顿单元硬切结果不超限", all(nlen(x) <= 160 for x in mixed_parts) and nlen("".join(mixed_parts)) == nlen(mixed),
      str([nlen(x) for x in mixed_parts]))
progseg.validate_segments(mixed, mixed_parts, allow_short_tail=True)
check("混排-超限停顿单元内硬切放行", True)

# 4.1 多样文本边缘形态
many = "，".join(["甲" * 90] * 20) + "。"
many_segs = progseg.segment_text(many)
progseg.validate_segments(many, many_segs, allow_short_tail=True)
check("多样-多停顿单元全部按停顿成段", len(many_segs) == 20 and all(nlen(x) == 91 for x in many_segs),
      str([nlen(x) for x in many_segs]))
short_mid = "甲" * 150 + "，" + "乙" * 25 + "，" + "丙" * 150 + "。"
short_mid_segs = progseg.segment_text(short_mid)
progseg.validate_segments(short_mid, short_mid_segs, allow_short_tail=False)
check("多样-停顿切法产生低于下限碎片时整句均衡硬切",
      all(30 <= nlen(x) <= 160 for x in short_mid_segs) and "".join(short_mid_segs) == short_mid,
      str([nlen(x) for x in short_mid_segs]))
quote_atom = "甲" * 85 + "”" + "乙" * 85
quote_parts = progseg._hard_parts(quote_atom, 160, 30)
check("多样-硬切优先落在右引号收尾",
      quote_parts[0].endswith("”") and all(30 <= nlen(x) <= 160 for x in quote_parts),
      str([nlen(x) for x in quote_parts]))
lead_punct = "。" + "甲" * 100 + "，" + "乙" * 100 + "。"
lead_segs = progseg.segment_text(lead_punct)
progseg.validate_segments(lead_punct, lead_segs, allow_short_tail=True)
check("多样-句首游离标点不丢弃不超限",
      "".join(lead_segs) == lead_punct and all(nlen(x) <= 160 for x in lead_segs),
      str([nlen(x) for x in lead_segs]))
nl_mid = "甲" * 80 + "\n\t" + "乙" * 80 + "，丙" * 20 + "。"
nl_segs = progseg.segment_text(nl_mid)
progseg.validate_segments(nl_mid, nl_segs, allow_short_tail=True)
check("多样-续行合并后按非空白流定位通过", all(nlen(x) <= 160 for x in nl_segs),
      str([nlen(x) for x in nl_segs]))
try:
    progseg.segment_text("、……\n，")
    check("多样-纯标点自然段明确报错", False, "未抛错")
except progseg.SegValidationError:
    check("多样-纯标点自然段明确报错", True)

# 段落组合不超过上限且不留尾部碎片
para = "短句一。短句二。短句三。" + "长句内容" * 52 + "。"
seg2 = progseg.segment_text(para)
progseg.validate_segments(para, seg2, allow_short_tail=True)
check("切段-整段覆盖一致", "".join(x.replace(" ", "") for x in seg2) == para.replace(" ", ""))

# 4. 校验层拒绝
expect_error("校验-拼接不一致", lambda: progseg.validate_segments("甲乙丙。丁。", ["甲乙丙。", "戊。"]))
expect_error("校验-超上限", lambda: progseg.validate_segments("甲" * 161, ["甲" * 161]))
expect_error("校验-短完整句内按逗号拆",
             lambda: progseg.validate_segments("甲" * 20 + "，" + "乙" * 20 + "。", ["甲" * 20 + "，", "乙" * 20 + "。"]))
expect_error("校验-切在无标点处且句内有可用停顿",
             lambda: progseg.validate_segments("甲" * 100 + "，" + "乙" * 100 + "。",
                                               ["甲" * 100 + "，" + "乙" * 10, "乙" * 90 + "。"]))
expect_error("校验-纯标点段", lambda: progseg.validate_segments("正文。", ["。"]))
expect_error("校验-非完整句短段低于下限",
             lambda: progseg.validate_segments("甲" * 165, ["甲" * 5, "甲" * 160]))

# 4.5 硬换行截断完整句：续行合并 + 校验拒绝句内硬换行切断
nl_raw = "他怎么对的起自己的良心呢？明德忍不住的这\n\n样想。"
nl_clean = progseg.clean_chapter(nl_raw, head=False)["text"]
check("硬换行-续行直接合并无换行", "明德忍不住的这样想。" in nl_clean and "这\n样想" not in nl_clean, repr(nl_clean))
nl_segs = progseg.segment_text(nl_clean)
progseg.validate_segments(nl_clean, nl_segs, allow_short_tail=True)
check("硬换行-末尾合并为完整句", nl_segs[-1].endswith("明德忍不住的这样想。") and "明德忍不住的这样想。" in nl_segs[-1],
      repr(nl_segs[-1]))
expect_error("校验-拒绝句内硬换行切断短段", lambda: progseg.validate_segments("明德忍不住的这\n样想。", ["明德忍不住的这", "样想。"]))

# 5. 端到端 gen_chapter_gpt（不调用模型）
chapter_text = "\n".join([
    "第1章 测试",
    "作者：测试",
    "短句开场。第二句也很短。",
    "请收藏本站 www.ads.example",
    "长段落开始，" + "她慢慢走过去，" * 24 + "最后停在门口。",
    "“你到底想说什么？”",
])
chapter = {"index": 1, "title": "第1章 测试", "text": chapter_text}
with tempfile.TemporaryDirectory() as td:
    wd = Path(td)
    doc = annotate.gen_chapter_gpt(wd, chapter)
    check("端到端-模式与版本", doc.get("mode") == "program_seg" and doc.get("seg_ver") == progseg.SEG_VER)
    check("端到端-逐字覆盖清洗正文", "".join(l["text"] for l in doc["lines"]).replace(" ", "") ==
          progseg.clean_chapter(chapter_text, title=chapter["title"])["text"].replace("\n", "").replace(" ", ""))
    check("端到端-切段稿可复用判定", annotate.script_ready(wd, 1, gpt=True))
    old_doc = dict(doc, mode="gpt_seg")
    progseg_atomic = wd / "script_gpt" / "ch0001.json"
    annotate.atomic_write_json(progseg_atomic, old_doc)
    check("端到端-旧模型稿不视为可复用", not annotate.script_ready(wd, 1, gpt=True))
    check("端到端-旧模型稿所有下游加载入口拒绝", annotate.load_script(wd, 1, gpt=True) is None)
    doc2 = annotate.gen_chapter_gpt(wd, chapter)
    check("端到端-旧模型稿被纯程序重切", doc2.get("mode") == "program_seg" and doc2.get("seg_ver") == progseg.SEG_VER)

# 6. 旧稿门禁 / 正文指纹 / 重切无条件清理 / 空稿不合成
with tempfile.TemporaryDirectory() as td:
    wd = Path(td)
    doc = annotate.gen_chapter_gpt(wd, chapter)
    check("门禁-新版稿带正文与参数指纹", bool(doc.get("src_sha1")) and bool(doc.get("seg_fp")))
    check("门禁-新版稿可加载可复用", annotate.load_script(wd, 1, gpt=True) is not None
          and annotate.script_ready(wd, 1, gpt=True, chapter=chapter))
    # 旧版本号
    annotate.atomic_write_json(annotate.script_path(wd, 1, gpt=True), dict(doc, seg_ver=progseg.SEG_VER - 1))
    check("门禁-旧版本稿被拒绝", annotate.load_script(wd, 1, gpt=True) is None and not annotate.script_ready(wd, 1, gpt=True))
    # 篡改正文但保留旧指纹
    bad = json.loads(json.dumps(doc, ensure_ascii=False))
    bad["lines"][0]["text"] = bad["lines"][0]["text"] + "多字"
    annotate.atomic_write_json(annotate.script_path(wd, 1, gpt=True), bad)
    check("门禁-正文篡改指纹不符被拒绝", annotate.load_script(wd, 1, gpt=True) is None)
    # 章节正文变化：字段自洽但 fingerprint 与当前章节不符，不可复用
    annotate.atomic_write_json(annotate.script_path(wd, 1, gpt=True), doc)
    changed = dict(chapter, text=chapter["text"] + "\n新增一句。")
    check("指纹-当前章节正文变化后不视为可复用", not annotate.script_ready(wd, 1, gpt=True, chapter=changed))
    # 重切时旧稿损坏/旧 marker/WAV/live 全部清理
    (wd / "synth").mkdir(exist_ok=True)
    (wd / "live").mkdir(exist_ok=True)
    annotate.atomic_write_json(wd / "synth" / "ch0001.json", {"ver": 1, "voice": "x", "lines": 1})
    (wd / "synth" / "ch0001.wav").write_bytes(b"oldwav")
    (wd / "live" / "ch0001_0000_deadbeef.wav").write_bytes(b"oldlive")
    annotate.atomic_write_json(annotate.script_path(wd, 1, gpt=True), dict(doc, mode="gpt_seg", lines=[{"text": "旧稿"}], seg_ver=1))
    doc3 = annotate.gen_chapter_gpt(wd, chapter)
    check("重切-旧稿无效时清理 marker/WAV/live",
          not (wd / "synth" / "ch0001.json").exists()
          and not (wd / "synth" / "ch0001.wav").exists()
          and not list((wd / "live").glob("ch0001_*.wav")))
    check("重切-生成新稿通过门禁", annotate.load_script(wd, 1, gpt=True) is not None
          and annotate.script_ready(wd, 1, gpt=True, chapter=chapter))
    # 空稿：仅标题/作者/广告行
    empty_ch = {"index": 9, "title": "第9章 空章",
                "text": "第9章 空章\n作者：测试\n请收藏本站 www.ads.example\n（本章完）"}
    (wd / "synth" / "ch0009.wav").write_bytes(b"oldwav")
    annotate.atomic_write_json(wd / "synth" / "ch0009.json", {"ver": 1, "voice": "x", "lines": 1})
    edoc = annotate.gen_chapter_gpt(wd, empty_ch)
    check("空稿-生成空 lines 标记", edoc.get("lines") == [] and edoc.get("empty") is True)
    check("空稿-不算 ready", not annotate.script_ready(wd, 9, gpt=True)
          and not annotate.script_ready(wd, 9, gpt=True, chapter=empty_ch))
    check("空稿-所有下游加载返回空", annotate.load_script(wd, 9, gpt=True) is None)
    try:
        synth.synth_chapter(wd, empty_ch, {"lines": []}, "旁白", None)
        check("空稿-合成拒绝生成静音成品", False, "未抛错")
    except TTSError:
        check("空稿-合成拒绝生成静音成品", True)
    check("空稿-不产生章节 WAV 与 marker",
          not (wd / "synth" / "ch0009.wav").exists() and not (wd / "synth" / "ch0009.json").exists())

# 7. 含空白长度口径：非空白计数，整条送合成不二次拆段
ws_sample = "甲" * 80 + " " * 13 + "甲" * 78
check("长度-样本非空白158且总长171", nlen(ws_sample) == 158 and len(ws_sample) == 171, f"{nlen(ws_sample)}/{len(ws_sample)}")
progseg.validate_segments(ws_sample, [ws_sample], allow_short_tail=True)
check("长度-含空白条目符合程序切段口径", True)
sp = textutil.split_gpt_natural(ws_sample, config.SOVITS_MAX_CHARS)
ad = tts.GPTSoVITSAdapter._split_text(ws_sample)
check("长度-适配器整条送合成不二次拆段", sp == [ws_sample] and ad == [ws_sample], f"{len(sp)}/{len(ad)}")

# 8. 第2470章真实重切（本地有书库产物时）
ch2470_path = ROOT / "work" / "色库全书(331)_f68d8a0c" / "chapters.json"
if ch2470_path.exists():
    chs = json.loads(ch2470_path.read_text(encoding="utf-8"))
    ch = next(x for x in chs if int(x["index"]) == 2470)
    clean_res = progseg.clean_chapter(ch["text"], title=ch.get("title"))
    clean_text = clean_res["text"]
    segs2470 = progseg.segment_text(clean_text)
    progseg.validate_segments(clean_text, segs2470, allow_short_tail=True)
    check("2470-跨行短段合并为末尾完整句", segs2470[-1].endswith("明德忍不住的这样想。") and nlen(segs2470[-1]) == 36,
          f"{len(segs2470)} {nlen(segs2470[-1])} {segs2470[-1][-20:]!r}")
    check("2470-最大非空白不超过160", max(nlen(x) for x in segs2470) <= config.GPT_SEG_MAX,
          str(max(nlen(x) for x in segs2470)))
    check("2470-原文逐字连续", nlen("".join(segs2470)) == nlen(clean_text))
    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        d2470 = annotate.gen_chapter_gpt(wd, ch)
        check("2470-端到端重切通过门禁", d2470.get("mode") == "program_seg"
              and d2470.get("seg_ver") == progseg.SEG_VER
              and annotate.load_script(wd, 2470, gpt=True) is not None
              and annotate.script_ready(wd, 2470, gpt=True, chapter=ch))
        print(f"INFO 第2470章实际重切条数={len(d2470.get('lines', []))}（旧稿317；跨行截断共10处全部续行合并）")

# 9. 第2231章真实重切（从零开始；块2为1909字无句末标点长句，其中178字停顿单元超160必须硬切）
ch2231_path = ROOT / "work" / "从零开始_-_雷云风暴_-_3423CHS_beaedeba" / "chapters.json"
if ch2231_path.exists():
    chs = json.loads(ch2231_path.read_text(encoding="utf-8"))
    ch = next(x for x in chs if int(x["index"]) == 2231)
    blocks = annotate.gpt_chapter_blocks(ch)
    for i, b in enumerate(blocks):
        segs = progseg.segment_text(b["text"])
        progseg.validate_segments(b["text"], segs, allow_short_tail=(i == len(blocks) - 1))
    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        d2231 = annotate.gen_chapter_gpt(wd, ch)
        check("2231-超长停顿单元硬切整章端到端通过", d2231.get("mode") == "program_seg"
              and len(d2231.get("lines", [])) > 0
              and annotate.script_ready(wd, 2231, gpt=True, chapter=ch),
              f"lines={len(d2231.get('lines', []))} blocks={d2231.get('blocks')}")
        print(f"INFO 第2231章实际重切条数={len(d2231.get('lines', []))}（5块；块2=1909字长句）")

print("=" * 40)
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
print("ALL PASS")
