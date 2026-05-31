"""风格自动筛查脚本

对论文稿件文本执行词面筛查、句法筛查和可选的文风配置审计，输出高风险位置列表。
运行方式：
  py audit_style.py <稿件路径> [--output <输出路径>]
  py audit_style.py <稿件路径> --profile verbose-explanatory  # 启用文风配置审计
"""

import re
import sys
import json
from pathlib import Path


# 词面筛查规则库
LEXICAL_PATTERNS = {
    "contrastive_shells": {
        "patterns": [
            r"一方面.{0,50}另一方面",
            r"不仅仅是.{0,50}更是",
            r"不是.{0,30}而是",
        ],
        "exempt": [
            r"不是.{0,30}而是.{0,80}(定律|定理|原理|定义|公式|假设)",
        ],
    },
    "grand_narrative_fillers": {
        "patterns": [
            r"随着.{0,50}的(不断发展|不断深入|日益)",
            r"在.{0,50}(背景下|大背景下|环境之下|语境下)",
            r"(进入|步入).{0,20}(以来|以后|之后)",
        ],
        "exempt": [],
    },
    "sermon_tone": {
        "patterns": [
            r"应当认识到",
            r"必须明确",
            r"我们要坚持",
            r"具有重要意义",
            r"发挥着关键作用",
            r"(至关|极其|非常)重要",
        ],
        "exempt": [],
    },
    "anthropomorphic_metaphors": {
        "patterns": [
            r"(理论|模型|数据|现象|算法|方法)\s*(告诉|表明|指出|揭示|暗示)",
            r"扮演了.{0,10}(角色|作用)",
            r"如同一座桥梁",
            r"打开了.{0,10}(大门|窗口)",
        ],
        "exempt": [
            r"数据表明.{0,80}(P\s*[<≤]|显著|统计|检验)",
        ],
    },
    "direct_address": {
        "patterns": [
            r"读者可以(发现|看到|注意到)",
            r"我们看到",
            r"我们不难理解",
            r"笔者",
            r"本文作者",
        ],
        "exempt": [],
    },
    "casual_web_phrases": {
        "patterns": [
            r"说白了",
            r"一句话(总结|来说|概括)",
            r"讲道理",
            r"其实",
        ],
        "exempt": [],
    },
    "translated_academicese": {
        "patterns": [
            r"被广泛应用",
            r"被广泛认为",
            r"被普遍接受",
            r"基于.{0,20}的.{0,20}的",
        ],
        "exempt": [],
    },
    "meta_writing": {
        "patterns": [
            r"^(本章|本节|本文)将(讨论|介绍|说明|阐述|分析|探讨)",
            r"^(下面|接下来|接下去).{0,10}(来看|介绍|说明)",
            r"综上所述",
            r"总而言之",
            r"值得注意的是",
            r"需要指出的是",
            r"不难发现",
            r"可以看出",
        ],
        "exempt": [],
    },
}

# 句法筛查规则库
SYNTAX_PATTERNS = {
    "sentence_length_over_80_chars": {
        "check": lambda text: find_long_sentences(text, 80),
    },
    "excessive_de_chain": {
        "check": lambda text: find_excessive_de(text, 4),
    },
    "repeated_connectors": {
        "check": lambda text: find_repeated_connectors(text),
    },
    "unclear_subject_predicate": {
        "check": lambda text: find_subject_predicate_distance(text, 15),
    },
}

# 常见连接词
CONNECTORS = {"然而", "因此", "此外", "同时", "但是", "所以", "而且", "进而", "另外", "总之"}

# 中文搭配审计：高风险搭配映射
COLLOCATION_RISK = {
    "模型巨大": {"reason": "模型搭配规模词，不搭配体积词", "suggestion": "模型规模较大"},
    "训练稳定": {"reason": "训练过程搭配'使稳定'", "suggestion": "使得训练过程更稳定"},
    "指标高低": {"reason": "指标用数值变化描述", "suggestion": "指标上升/下降/波动"},
    "模型轻": {"reason": "模型不用质量词", "suggestion": "轻量化模型"},
    "结果好": {"reason": "需说明好在何处", "suggestion": "准确率提升/收敛更快"},
    "算法快": {"reason": "需说明快的维度", "suggestion": "推理时间更短"},
}

# 文风配置审计：应替换但未替换的原文残留
PROFILE_REPLACEMENTS = [
    (r"采用(?!.{0,5}(算法|方法|技术|框架|模型|格式|标准|协议|规范|方案|策略))", "采用 → 运用/选用"),
    (r"(?<!使)使用(?!.{0,5}(算法|方法|技术|框架|模型|格式|标准|协议|规范|方案|者|量|率))", "使用 → 运用/借助"),
    (r"基于(?!.{0,5}(算法|模型|数据|事实|原理))", "基于 → 鉴于/基于……来开展"),
    (r"利用(?!.{0,5}(算法|模型|数据|特征))", "利用 → 借助/运用/凭借"),
    (r"通过.{0,10}(方式|途径|方法)", "通过…… → 借助/依靠/凭借"),
    (r"符合(?!.{0,5}(标准|规范|要求|条件|预期|定义))", "符合 → 契合"),
    (r"适合(?!.{0,5}(算法|模型|场景|条件))", "适合 → 适宜"),
    (r"特点(?!.{0,5}(是|在于|有))", "特点 → 特性"),
    (r"极大(?!.{0,5}(地|程度|的|了))", "极大 → 极大程度"),
    (r"立即", "立即 → 马上"),
]

# 文风配置审计：括号未整合检查
BRACKET_PATTERNS = [
    (r"([\u4e00-\u9fa5]+)[（(]([A-Za-z\u4e00-\u9fa5，,、\s]+)[）)]", "括号应整合（如'XXX（YYY）'→'YYY也就是XXX'）"),
]

# 文风配置审计：硬性禁止
HARD_BANS = [
    (r".{0,5}呢(?!.{0,5}(么|喃))", "禁止口语化'xxx呢'", "blocker"),
    (r"至于.{0,5}呢", "禁止'至于xxx呢'", "blocker"),
    (r"咋整", "禁止口语化'咋整'", "blocker"),
    (r"嘛(?!.{0,5}(烦|痹))", "禁止语气词'嘛'", "warning"),
    (r"(?<!\w)咱们(?!\w)", "禁止第一人称'咱们'", "warning"),
    (r"(?<!\w)我(?![\w}])", "注意检查第一人称'我'是否由改写层引入", "info"),
]


def find_long_sentences(text, limit):
    """查找超过限制字数的句子"""
    results = []
    sentences = re.split(r"[。！？\n]", text)
    for i, sent in enumerate(sentences):
        clean = sent.strip()
        if len(clean) > limit:
            results.append({
                "line": i + 1,
                "context": clean[:100] + "..." if len(clean) > 100 else clean,
                "length": len(clean),
            })
    return results


def find_excessive_de(text, limit):
    """查找'的'字过多的句子"""
    results = []
    sentences = re.split(r"[。！？\n]", text)
    for i, sent in enumerate(sentences):
        count = sent.count("的")
        if count >= limit:
            clean = sent.strip()
            results.append({
                "line": i + 1,
                "context": clean[:100] + "..." if len(clean) > 100 else clean,
                "de_count": count,
            })
    return results


def find_repeated_connectors(text):
    """查找连续段落使用同一连接词开头"""
    results = []
    paragraphs = text.split("\n\n")
    prev_connector = None
    for i, para in enumerate(paragraphs):
        para = para.strip()
        if not para:
            continue
        for conn in CONNECTORS:
            if para.startswith(conn):
                if conn == prev_connector:
                    results.append({
                        "paragraph": i + 1,
                        "connector": conn,
                        "context": para[:80],
                    })
                prev_connector = conn
                break
        else:
            prev_connector = None
    return results


def find_subject_predicate_distance(text, limit):
    """查找主谓距离过长（粗略：逗号间隔过长）"""
    results = []
    sentences = re.split(r"[。！？\n]", text)
    for i, sent in enumerate(sentences):
        sent = sent.strip()
        if not sent:
            continue
        parts = re.split(r"[，,]", sent)
        if len(parts) >= 2:
            first_segment = parts[0]
            if len(first_segment) < 3:
                continue
            if len(first_segment) > limit:
                results.append({
                    "line": i + 1,
                    "context": sent[:100] + "..." if len(sent) > 100 else sent,
                    "first_segment_length": len(first_segment),
                })
    return results


def check_lexical_patterns(text):
    """执行词面筛查"""
    findings = []
    lines = text.split("\n")

    for category, rule in LEXICAL_PATTERNS.items():
        for pattern in rule["patterns"]:
            for i, line in enumerate(lines, 1):
                match = re.search(pattern, line)
                if not match:
                    continue
                matched_text = match.group(0)
                is_exempt = False
                for exempt_pattern in rule["exempt"]:
                    if re.search(exempt_pattern, line):
                        is_exempt = True
                        break
                if is_exempt:
                    continue
                findings.append({
                    "type": "lexical",
                    "category": category,
                    "line": i,
                    "matched": matched_text,
                    "context": line.strip()[:120],
                })

    return findings


def check_collocations(text):
    """执行中文搭配审计"""
    findings = []
    lines = text.split("\n")
    for i, line in enumerate(lines, 1):
        for pattern, info in COLLOCATION_RISK.items():
            if pattern in line:
                findings.append({
                    "type": "collocation",
                    "line": i,
                    "matched": pattern,
                    "reason": info["reason"],
                    "suggestion": info["suggestion"],
                    "context": line.strip()[:120],
                })
    return findings


def check_syntax_patterns(text):
    """执行句法筛查"""
    findings = []
    for category, rule in SYNTAX_PATTERNS.items():
        for item in rule["check"](text):
            item["type"] = "syntax"
            item["category"] = category
            findings.append(item)
    return findings


def check_profile_replacements(text):
    """检查应替换但未替换的原文残留"""
    findings = []
    lines = text.split("\n")
    for pattern, suggestion in PROFILE_REPLACEMENTS:
        for i, line in enumerate(lines, 1):
            for match in re.finditer(pattern, line):
                findings.append({
                    "type": "profile",
                    "category": "unreplaced_vocabulary",
                    "line": i,
                    "matched": match.group(0).strip(),
                    "suggestion": suggestion,
                    "context": line.strip()[:120],
                })
    return findings


def check_bracket_integration(text):
    """检查未整合的括号"""
    findings = []
    lines = text.split("\n")
    for pattern, suggestion in BRACKET_PATTERNS:
        for i, line in enumerate(lines, 1):
            for match in re.finditer(pattern, line):
                findings.append({
                    "type": "profile",
                    "category": "unintegrated_bracket",
                    "line": i,
                    "matched": match.group(0).strip()[:80],
                    "suggestion": suggestion,
                    "context": line.strip()[:120],
                })
    return findings


def check_hard_bans(text):
    """检查硬性禁止项"""
    findings = []
    lines = text.split("\n")
    for pattern, description, severity in HARD_BANS:
        for i, line in enumerate(lines, 1):
            for match in re.finditer(pattern, line):
                findings.append({
                    "type": "profile",
                    "category": "hard_ban",
                    "line": i,
                    "matched": match.group(0).strip(),
                    "description": description,
                    "severity": severity,
                    "context": line.strip()[:120],
                })
    return findings


def check_profile_compliance(text):
    """执行完整的文风配置合规检查"""
    findings = []
    findings.extend(check_profile_replacements(text))
    findings.extend(check_bracket_integration(text))
    findings.extend(check_hard_bans(text))
    return findings
    """执行完整筛查"""
    path = Path(filepath)
    if not path.exists():
        print(f"错误：文件不存在 - {filepath}", file=sys.stderr)
        sys.exit(1)

    text = path.read_text(encoding="utf-8")
    findings = []

    findings.extend(check_lexical_patterns(text))
    findings.extend(check_collocations(text))
    findings.extend(check_syntax_patterns(text))

    return findings


def audit(filepath, profile=None):
    """执行完整筛查"""
    path = Path(filepath)
    if not path.exists():
        print(f"错误：文件不存在 - {filepath}", file=sys.stderr)
        sys.exit(1)

    text = path.read_text(encoding="utf-8")
    findings = []

    findings.extend(check_lexical_patterns(text))
    findings.extend(check_collocations(text))
    findings.extend(check_syntax_patterns(text))

    if profile == "verbose-explanatory":
        findings.extend(check_profile_compliance(text))

    return findings


def main():
    if len(sys.argv) < 2:
        print("用法：py audit_style.py <稿件路径> [--profile <profile_name>] [--output <输出路径>]")
        sys.exit(1)

    filepath = sys.argv[1]
    profile = None
    output_path = None

    # 解析参数
    args = sys.argv[2:]
    i = 0
    while i < len(args):
        if args[i] == "--profile" and i + 1 < len(args):
            profile = args[i + 1]
            i += 2
        elif args[i] == "--output" and i + 1 < len(args):
            output_path = args[i + 1]
            i += 2
        else:
            i += 1

    findings = audit(filepath, profile=profile)

    result = {
        "file": filepath,
        "profile": profile,
        "total_findings": len(findings),
        "findings": findings,
    }

    output = json.dumps(result, ensure_ascii=False, indent=2)

    if output_path:
        Path(output_path).write_text(output, encoding="utf-8")
        mode_desc = f"（{profile} 模式）" if profile else ""
        print(f"筛查完成{mode_desc}，共发现 {len(findings)} 处问题，结果已写入 {output_path}")
    else:
        print(output)


if __name__ == "__main__":
    main()
