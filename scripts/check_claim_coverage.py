"""声称覆盖状态检查脚本

读取声称矩阵（JSON），检查每个声称的覆盖状态，标记 weak 和 placeholder 项。
运行方式：py check_claim_coverage.py <声称矩阵JSON路径> [--output <输出路径>]
"""

import sys
import json
from pathlib import Path


def check_coverage(claim_matrix):
    """检查声称矩阵的覆盖状态"""
    total = len(claim_matrix)
    covered = 0
    weak = 0
    placeholder = 0
    issues = []

    for item in claim_matrix:
        status = item.get("coverage_status", "unknown")
        source_ids = item.get("source_ids", [])

        if status == "covered":
            covered += 1
        elif status == "weak":
            weak += 1
            issues.append({
                "claim_id": item.get("claim_id", "unknown"),
                "node_id": item.get("node_id", "unknown"),
                "claim_text": item.get("claim_text", ""),
                "source_count": len(source_ids),
                "source_types": item.get("source_types", []),
                "issue": "只有单一来源支撑，建议补强或降级声称强度",
                "severity": "warning",
            })
        elif status == "placeholder":
            placeholder += 1
            issues.append({
                "claim_id": item.get("claim_id", "unknown"),
                "node_id": item.get("node_id", "unknown"),
                "claim_text": item.get("claim_text", ""),
                "source_count": 0,
                "issue": "完全无来源支撑，必须补充材料或删除该声称",
                "severity": "blocker",
            })
        else:
            issues.append({
                "claim_id": item.get("claim_id", "unknown"),
                "node_id": item.get("node_id", "unknown"),
                "claim_text": item.get("claim_text", ""),
                "issue": f"未知覆盖状态：{status}",
                "severity": "warning",
            })

    coverage_rate = (covered / total * 100) if total > 0 else 0

    return {
        "total_claims": total,
        "covered": covered,
        "weak": weak,
        "placeholder": placeholder,
        "coverage_rate": round(coverage_rate, 1),
        "issues": issues,
    }


def check_empty_sources(claim_matrix):
    """检查来源ID为空的声称"""
    empty_claims = []
    for item in claim_matrix:
        source_ids = item.get("source_ids", [])
        if not source_ids and item.get("coverage_status") not in ("placeholder",):
            empty_claims.append({
                "claim_id": item.get("claim_id", "unknown"),
                "node_id": item.get("node_id", "unknown"),
                "claim_text": item.get("claim_text", ""),
                "issue": "声称标记为非placeholder但source_ids为空",
                "severity": "blocker",
            })
    return empty_claims


def check_node_coverage(claim_matrix):
    """按论证节点聚合覆盖状态"""
    nodes = {}
    for item in claim_matrix:
        node_id = item.get("node_id", "unknown")
        if node_id not in nodes:
            nodes[node_id] = {"total": 0, "covered": 0, "weak": 0, "placeholder": 0}
        nodes[node_id]["total"] += 1
        status = item.get("coverage_status", "unknown")
        if status in nodes[node_id]:
            nodes[node_id][status] += 1

    node_issues = []
    for node_id, stats in nodes.items():
        coverage = (stats["covered"] / stats["total"] * 100) if stats["total"] > 0 else 0
        if stats["placeholder"] > 0:
            node_issues.append({
                "node_id": node_id,
                "total_claims": stats["total"],
                "placeholder_count": stats["placeholder"],
                "weak_count": stats["weak"],
                "coverage_pct": round(coverage, 1),
                "status": "blocked",
                "issue": f"节点 {node_id} 有 {stats['placeholder']} 个无来源声称，阻断该节点正文生成",
            })
        elif stats["weak"] > stats["total"] * 0.5:
            node_issues.append({
                "node_id": node_id,
                "total_claims": stats["total"],
                "placeholder_count": stats["placeholder"],
                "weak_count": stats["weak"],
                "coverage_pct": round(coverage, 1),
                "status": "weak",
                "issue": f"节点 {node_id} 超过半数声称只有单一来源支撑",
            })

    return nodes, node_issues


def main():
    if len(sys.argv) < 2:
        print("用法：py check_claim_coverage.py <声称矩阵JSON路径> [--output <输出路径>]")
        sys.exit(1)

    filepath = sys.argv[1]
    output_path = None
    if len(sys.argv) >= 4 and sys.argv[2] == "--output":
        output_path = sys.argv[3]

    path = Path(filepath)
    if not path.exists():
        print(f"错误：文件不存在 - {filepath}", file=sys.stderr)
        sys.exit(1)

    claim_matrix = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(claim_matrix, list):
        print("错误：声称矩阵应为 JSON 数组", file=sys.stderr)
        sys.exit(1)

    coverage = check_coverage(claim_matrix)
    empty_sources = check_empty_sources(claim_matrix)
    nodes, node_issues = check_node_coverage(claim_matrix)

    all_issues = coverage["issues"] + empty_sources
    blockers = [i for i in all_issues if i.get("severity") == "blocker"]
    warnings = [i for i in all_issues if i.get("severity") == "warning"]

    result = {
        "file": filepath,
        "summary": {
            "total_claims": coverage["total_claims"],
            "coverage_rate": coverage["coverage_rate"],
            "blockers": len(blockers),
            "warnings": len(warnings),
            "node_blockers": len([n for n in node_issues if n["status"] == "blocked"]),
            "node_warnings": len([n for n in node_issues if n["status"] == "weak"]),
        },
        "claim_issues": all_issues,
        "node_issues": node_issues,
        "node_stats": {k: v for k, v in nodes.items()},
        "verdict": (
            "PASS — 所有声称覆盖充分"
            if not blockers and not node_issues
            else f"FAIL — {len(blockers)} 个阻塞项, {len(warnings)} 个警告项, {len(node_issues)} 个节点问题"
        ),
    }

    output = json.dumps(result, ensure_ascii=False, indent=2)

    if output_path:
        Path(output_path).write_text(output, encoding="utf-8")
        print(f"覆盖检查完成，{result['verdict']}，结果已写入 {output_path}")
    else:
        print(output)


if __name__ == "__main__":
    main()
