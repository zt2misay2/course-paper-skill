"""占位符抽取脚本

从论文草稿中提取所有标准占位符，汇总为材料空位清单。
运行方式：py extract_placeholders.py <稿件路径> [--output <输出路径>]
"""

import re
import sys
import json
from pathlib import Path


# 占位符语法模式
PLACEHOLDER_PATTERNS = [
    (r"\[NEED_EVIDENCE:\s*(.*?)\]", "NEED_EVIDENCE", "论点缺乏材料支撑"),
    (r"\[NEED_CITATION:\s*(.*?)\]", "NEED_CITATION", "引用信息待核对"),
    (r"\[NEED_USER_DECISION:\s*(.*?)\]", "NEED_USER_DECISION", "需要用户确认论证方向"),
    (r"\[WEAK_CLAIM:\s*(.*?)\]", "WEAK_CLAIM", "声称只有单一材料支撑"),
    (r"\[NEED_METHOD_DETAIL:\s*(.*?)\]", "NEED_METHOD_DETAIL", "方法细节缺失"),
]


def extract_placeholders(text):
    """从文本中提取所有占位符"""
    placeholders = []
    placeholder_id = 1

    lines = text.split("\n")
    for line_num, line in enumerate(lines, 1):
        for pattern, ptype, description in PLACEHOLDER_PATTERNS:
            for match in re.finditer(pattern, line):
                placeholders.append({
                    "placeholder_id": f"P{placeholder_id:03d}",
                    "type": ptype,
                    "type_description": description,
                    "line": line_num,
                    "content": match.group(1).strip(),
                    "context": line.strip()[:200],
                })
                placeholder_id += 1

    return placeholders


def group_by_type(placeholders):
    """按类型分组"""
    groups = {}
    for p in placeholders:
        ptype = p["type"]
        if ptype not in groups:
            groups[ptype] = []
        groups[ptype].append(p)
    return groups


def assess_coverage(placeholders, text):
    """评估材料覆盖状况，给出整体建议"""
    if not placeholders:
        return "稿件约占位符，材料覆盖可能充分。建议通过证据审计进一步确认。"

    type_counts = {}
    for p in placeholders:
        ptype = p["type"]
        type_counts[ptype] = type_counts.get(ptype, 0) + 1

    suggestions = []

    if "NEED_EVIDENCE" in type_counts:
        count = type_counts["NEED_EVIDENCE"]
        suggestions.append(f"- {count} 处论点缺乏材料支撑，建议补充案例、数据或课程材料后重新生成受影响段落。")

    if "NEED_CITATION" in type_counts:
        count = type_counts["NEED_CITATION"]
        suggestions.append(f"- {count} 处引用信息待核对，请确认作者、年份、页码或来源后更新文献卡片。")

    if "NEED_USER_DECISION" in type_counts:
        count = type_counts["NEED_USER_DECISION"]
        suggestions.append(f"- {count} 处论证方向需要用户确认，请审阅后给出保留、调整或删除的决策。")

    if "WEAK_CLAIM" in type_counts:
        count = type_counts["WEAK_CLAIM"]
        suggestions.append(f"- {count} 处声称仅靠单一材料支撑，建议补充材料或降级声称强度。")

    if "NEED_METHOD_DETAIL" in type_counts:
        count = type_counts["NEED_METHOD_DETAIL"]
        suggestions.append(f"- {count} 处方法细节缺失，请补充调查方法、样本条件或访谈对象说明。")

    lines = [f"发现 {len(placeholders)} 个占位符，分布如下："]
    lines.extend(suggestions)
    lines.append("")
    if "NEED_EVIDENCE" in type_counts or "WEAK_CLAIM" in type_counts:
        lines.append("对于需要证据补充的项，可以选择：")
        lines.append("  (A) supply — 提供材料，系统将重新生成受影响段落")
        lines.append("  (B) downgrade — 降级为有限声称，缩减该论点的声称强度")
        lines.append("  (C) remove — 删除该论点及相关章节")
        lines.append("  (D) keep_as_draft — 保留为草稿，在初稿阶段允许存在")

    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        print("用法：py extract_placeholders.py <稿件路径> [--output <输出路径>]")
        sys.exit(1)

    filepath = sys.argv[1]
    output_path = None
    if len(sys.argv) >= 4 and sys.argv[2] == "--output":
        output_path = sys.argv[3]

    path = Path(filepath)
    if not path.exists():
        print(f"错误：文件不存在 - {filepath}", file=sys.stderr)
        sys.exit(1)

    text = path.read_text(encoding="utf-8")
    placeholders = extract_placeholders(text)
    grouped = group_by_type(placeholders)
    assessment = assess_coverage(placeholders, text)

    result = {
        "file": filepath,
        "total_placeholders": len(placeholders),
        "by_type": {k: len(v) for k, v in grouped.items()},
        "placeholders": placeholders,
        "assessment": assessment,
    }

    output = json.dumps(result, ensure_ascii=False, indent=2)

    if output_path:
        Path(output_path).write_text(output, encoding="utf-8")
        print(f"抽取完成，共发现 {len(placeholders)} 个占位符，结果已写入 {output_path}")
    else:
        print(output)


if __name__ == "__main__":
    main()
