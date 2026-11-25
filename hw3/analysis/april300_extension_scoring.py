"""Pure scoring and aggregate reporting for the April300 exploratory extension."""

from collections import Counter

from hw3.analysis.april300_coverage import analyze_coverage
from hw3.evaluation import checks
from hw3.evaluation.independent_eval import mean, ndcg10, paired_description
from hw3.evaluation.paired_statistics import linear_percentile


FEATURE_VARIANTS = {
    "control_full": "Full Control",
    "no_buy_count": "No Buy Count",
    "no_category_affinity": "No Category Affinity",
    "no_popularity": "No Popularity",
    "buy_count_only": "Buy Count Only",
    "popularity_only": "Popularity Only",
}
CONTROL_VARIANTS = {f"control_k{k}": f"Control + A0，k={k}" for k in (0, 3, 5, 10)}
LATEST_BUY_VARIANTS = {f"latest_buy_k{k}": f"Latest Buy Top50 + A0，k={k}" for k in (0, 3, 5, 10)}
VARIANT_LABELS = {**FEATURE_VARIANTS, **CONTROL_VARIANTS, **LATEST_BUY_VARIANTS}
REFERENCE_LABELS = {
    "control": "原始 Control",
    "llm_a0": "原始 LLM A0",
    "starter_latest_buy_top50": "原始 Latest Buy Top50",
}
ENDPOINTS = {
    "control_full": "control",
    "control_k0": "llm_a0",
    "control_k10": "control",
    "latest_buy_k0": "llm_a0",
    "latest_buy_k10": "starter_latest_buy_top50",
}
BASES = {name: ("starter_latest_buy_top50" if name in LATEST_BUY_VARIANTS else "control")
         for name in VARIANT_LABELS}
POPULATIONS = (("all_users", "全部用户"), ("nonempty_truth", "非空真值"))
RANK_CASES = {
    "empty_truth": "无合资格买入",
    "zero_in_pool_positives": "非空真值且池内无相关项",
    "positives_outside_top50": "含池外相关项",
    "below_top50_oracle": "排序低于 Top50 oracle",
    "changed_ranking_identical_ndcg_vs_base": "较对应传统方法改序但同分",
    "higher_ndcg_vs_base": "较对应传统方法得分上升",
    "lower_ndcg_vs_base": "较对应传统方法得分下降",
    "changed_ranking_identical_ndcg_vs_a0": "较 A0 改序但同分",
}


def _ndcg_summary(rows, method):
    nonempty = [row for row in rows if row["coverage"]["truth_count"]]
    return {
        "ndcg_at_10_all_users": mean([row["ndcg_at_10"][method] for row in rows]),
        "ndcg_at_10_nonempty": mean([row["ndcg_at_10"][method] for row in nonempty]),
        "gap_to_top50_oracle_all_users": mean([row["oracle_gaps"][method] for row in rows]),
        "gap_to_top50_oracle_nonempty": mean([row["oracle_gaps"][method] for row in nonempty]),
        "new_llm_calls": 0,
    }


def _paired(rows, method, reference):
    outcomes = [
        (row["ndcg_at_10"][method] - row["ndcg_at_10"][reference],
         row["rankings"][method], row["rankings"][reference])
        for row in rows
    ]
    deltas = sorted(delta for delta, _, _ in outcomes)
    overlap = [len(set(left) & set(right)) for _, left, right in outcomes]
    histogram = Counter(overlap)
    return {
        **paired_description(deltas),
        **{name: linear_percentile(deltas, q) if deltas else None
           for name, q in (("minimum", 0), ("q1", .25), ("median", .5), ("q3", .75), ("maximum", 1))},
        "ranking_changed": sum(left != right for _, left, right in outcomes),
        "membership_changed": sum(count != 10 for count in overlap),
        "top1_changed": sum(left[0] != right[0] for _, left, right in outcomes),
        "mean_asset_overlap_at_10": mean([count / 10 for count in overlap]),
        "overlap_count_distribution": {str(count): histogram[count] for count in range(11)},
        "changed_ranking_identical_ndcg": sum(delta == 0 and left != right for delta, left, right in outcomes),
    }


def _case_diagnostics(row, method):
    coverage, ranks, scores = (row["coverage"], row["rankings"], row["ndcg_at_10"])
    base = BASES[method]
    delta = scores[method] - scores[base]
    return {
        "empty_truth": not coverage["truth_count"],
        "zero_in_pool_positives": bool(coverage["truth_count"] and not coverage["in_pool_positive_count"]),
        "positives_outside_top50": bool(coverage["out_of_pool_positive_count"]),
        "below_top50_oracle": bool(row["oracle_gaps"][method] > 1e-12),
        "changed_ranking_identical_ndcg_vs_base": delta == 0 and ranks[method] != ranks[base],
        "higher_ndcg_vs_base": delta > 0,
        "lower_ndcg_vs_base": delta < 0,
        "changed_ranking_identical_ndcg_vs_a0": scores[method] == scores["llm_a0"] and ranks[method] != ranks["llm_a0"],
    }


def score_extension(inputs, truth_document, variant_rankings, reference_rankings):
    """Score presealed prediction maps without reading files or creating rankings."""
    checks.validate_inputs(inputs)
    truth = checks.validate_truth(truth_document, inputs)
    checks.fields(variant_rankings, VARIANT_LABELS, "predeclared extension variants")
    checks.fields(reference_rankings, REFERENCE_LABELS, "sealed ranking references")
    rankings = {**reference_rankings, **variant_rankings}
    users = inputs["protocol"]["users"]
    checks.require(bool(users), "Frozen evaluation cohort is empty")
    for by_user in rankings.values():
        checks.require(type(by_user) is dict and set(by_user) == set(users), "Ranking cohort differs")
    for variant, reference in ENDPOINTS.items():
        checks.require(rankings[variant] == rankings[reference], "Reference or hybrid endpoint ranks differ")
    coverage, by_user_coverage = analyze_coverage(inputs, truth_document)

    rows = []
    case_counts = {method: dict.fromkeys(RANK_CASES, 0) for method in VARIANT_LABELS}
    examples = {method: {} for method in VARIANT_LABELS}
    for frozen in inputs["users"]:
        uid = frozen["user_id"]
        pool = set(frozen["candidate_ids"])
        cov = by_user_coverage[uid]
        user_ranks = {name: by_user[uid] for name, by_user in rankings.items()}
        checks.require(user_ranks["control"] == frozen["control_asset_ids"],
                       "Original Control differs from frozen inputs")
        scores = {}
        gaps = {}
        for method, rank in user_ranks.items():
            checks.ids(rank, 10)
            checks.require(set(rank) <= pool, "Ranked asset outside its frozen Top50")
            scores[method] = ndcg10(rank, truth[uid])
            gaps[method] = cov["oracle_top50_ndcg_at_10"] - scores[method]
            checks.require(gaps[method] >= -1e-12, "Top50 method exceeds its full-truth oracle")
        row = {
            "user_id": uid, "ndcg_at_10": scores, "rankings": user_ranks,
            "oracle_gaps": gaps, "coverage": cov, "case_categories": {},
        }
        for method in VARIANT_LABELS:
            selected = [key for key, present in _case_diagnostics(row, method).items() if present]
            row["case_categories"][method] = selected
            for key in selected:
                case_counts[method][key] += 1
                examples[method].setdefault(key, uid)
        rows.append(row)

    nonempty = [row for row in rows if row["coverage"]["truth_count"]]
    paired = {
        method: {
            reference: {"all_users": _paired(rows, method, reference),
                        "nonempty_truth": _paired(nonempty, method, reference)}
            for reference in dict.fromkeys(("control", "llm_a0", BASES[method]))
        }
        for method in VARIANT_LABELS
    }
    summary = {
        "status": "post_hoc_exploratory_historical_april300",
        "users": len(rows), "nonempty_truth_users": len(nonempty),
        "methods": {method: _ndcg_summary(rows, method) for method in rankings},
        "paired_differences": paired, "coverage": coverage, "case_counts": case_counts,
        "case_selection": "first matching user in frozen order per variant and category; categories may overlap",
        "new_llm_calls": 0, "window": {k: inputs["protocol"][k] for k in ("cutoff", "end_exclusive")},
        "truth_sha256": checks.sha(checks.canonical(truth_document)),
    }
    return summary, {"users": rows, "case_examples": examples}


def _number(value, places=4):
    return "—" if value is None else f"{value:.{places}f}"


def _score_row(label, entry):
    return (f"| {label} | {_number(entry['ndcg_at_10_all_users'])} | "
            f"{_number(entry['ndcg_at_10_nonempty'])} | "
            f"{_number(entry.get('gap_to_top50_oracle_all_users'))} | "
            f"{_number(entry.get('gap_to_top50_oracle_nonempty'))} | 0 |")


def _score_table(summary, title, variant_labels):
    return [
        f"### {title}", "",
        "| 方法 | 全部 nDCG@10 | 非空 nDCG@10 | 全部 oracle 差距 | 非空 oracle 差距 | 新 LLM 调用 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
        *[_score_row(label, summary["methods"][name]) for name, label in variant_labels.items()],
        "",
    ]


def _original_table(summary):
    refs = {name: summary["methods"][name] for name in REFERENCE_LABELS}
    old = summary.get("original", {}).get("methods", {})
    names = {"control": "原始 Control", "llm_a0": "原始 LLM A0", "llm_a1": "原始 LLM A1",
             "starter_latest_buy_top50": "原始 Latest Buy Top50",
             "starter_latest_buy_unrestricted": "原始 Latest Buy 全域"}
    for key in ("llm_a1", "starter_latest_buy_unrestricted"):
        if key in old:
            refs[key] = dict(old[key])
    coverage = summary["coverage"]
    if "llm_a1" in refs:
        for scope, oracle_key in (("all_users", "all_users"), ("nonempty", "nonempty_truth")):
            score = refs["llm_a1"][f"ndcg_at_10_{scope}"]
            cap = coverage[f"oracle_top50_ndcg_at_10_{oracle_key}"]
            refs["llm_a1"][f"gap_to_top50_oracle_{scope}"] = None if score is None else cap - score
    refs["oracle"] = {
        "ndcg_at_10_all_users": coverage["oracle_top50_ndcg_at_10_all_users"],
        "ndcg_at_10_nonempty": coverage["oracle_top50_ndcg_at_10_nonempty_truth"],
        "gap_to_top50_oracle_all_users": 0,
        "gap_to_top50_oracle_nonempty": 0 if summary["nonempty_truth_users"] else None,
    }
    names["oracle"] = "原始 Top50 oracle 上界"
    return _score_table({"methods": refs}, "原始方法与上界对照",
                        {key: name for key, name in names.items() if key in refs})


def _interpretation(summary):
    paired = summary["paired_differences"]
    omissions = ("no_buy_count", "no_category_affinity", "no_popularity")
    drops = {name: paired[name]["control"]["all_users"]["mean_difference"] for name in omissions}
    minimum = min(drops.values())
    names = "、".join(FEATURE_VARIANTS[name] for name in omissions if drops[name] == minimum)
    feature = (
        f"移除实验中，{names} 相对 Full Control 的总体均值降幅最大"
        f"（差值 {_number(minimum)}）。这反映本窗口、当前权重和其余特征共同作用下的观察结果。"
        if minimum < 0 else
        "三个单项移除的总体均值均未低于 Full Control，本批配对结果没有出现可用于判定最大降幅的单项。"
    )
    hybrids = ("control_k3", "control_k5", "latest_buy_k3", "latest_buy_k5")
    improved = [(VARIANT_LABELS[name], paired[name][BASES[name]]["all_users"]["mean_difference"])
                for name in hybrids if paired[name][BASES[name]]["all_users"]["mean_difference"] > 0]
    if improved:
        changes = "、".join(f"{name}（+{_number(delta)}）" for name, delta in improved)
        hybrid = ("以下保护式变体在本窗口的总体均值高于各自传统参考 " + changes
                  + "。这只是描述性增量，尚待独立数据检验。")
    else:
        hybrid = "四种中间保护强度在本窗口的总体均值均未高于各自传统参考，未观察到额外的 LLM 准确性贡献。"
    return [
        feature,
        hybrid,
        "相对 A0 的变化与相对传统参考的变化分别报告。后者才对应在该混合规则中加入已保存 A0 顺序的观察增量。",
        "原 A1 的操作中断与 Control 回退仍计入原始结果。扩展仅复用已保存 A0，未重试 A1 或新增模型调用。",
        "这些变体在原四月结果已知后提出。样本仅包含一个历史窗口，非空真值人数较少，"
        "检索覆盖有限，配对差异可能受既有结果影响。本文未新增显著性检验或置信区间。",
        "后续可在另行授权的独立开发集上预注册 Latest Buy Top50 与预定保护强度的比较，"
        "同时保留 Control 与 A0 参考，候选选择与最终验证使用不同数据。"
        "新数据、窗口或模型调用均需另行授权。正式课程隐藏榜单不进入本流程。",
    ]


def _contrast_table(summary):
    lines = [
        "| 变体 | 参考 | 人群 | n | 均差 | 最小 / Q1 / 中位 / Q3 / 最大 | 正 / 负 / 零 |",
        "| --- | --- | --- | ---: | ---: | --- | --- |",
    ]
    for method, refs in summary["paired_differences"].items():
        for reference, populations in refs.items():
            for key, label in POPULATIONS:
                v = populations[key]
                distribution = " / ".join(_number(v[q]) for q in ("minimum", "q1", "median", "q3", "maximum"))
                lines.append(f"| {VARIANT_LABELS[method]} | {REFERENCE_LABELS[reference]} | {label} | {v['n']} | "
                             f"{_number(v['mean_difference'])} | {distribution} | "
                             f"{v['positive']} / {v['negative']} / {v['zero']} |")
    return lines


def _ranking_table(summary):
    lines = [
        "| 变体 | 参考 | 平均 Overlap@10 | 顺序变更 | 集合变更 | Top1 变更 | 改序同分 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for method, refs in summary["paired_differences"].items():
        for reference, populations in refs.items():
            v = populations["all_users"]
            lines.append(f"| {VARIANT_LABELS[method]} | {REFERENCE_LABELS[reference]} | "
                         f"{_number(v['mean_asset_overlap_at_10'])} | {v['ranking_changed']} | "
                         f"{v['membership_changed']} | {v['top1_changed']} | {v['changed_ranking_identical_ndcg']} |")
    return lines


def _diagnostics(summary):
    columns = ["zero_in_pool_positives", "positives_outside_top50", "below_top50_oracle",
               "higher_ndcg_vs_base", "lower_ndcg_vs_base", "changed_ranking_identical_ndcg_vs_base"]
    headings = " | ".join(RANK_CASES[key] for key in columns)
    lines = [f"| 变体 | {headings} |", "| --- |" + " ---: |" * len(columns)]
    for method, counts in summary["case_counts"].items():
        lines.append(f"| {VARIANT_LABELS[method]} | "
                     + " | ".join(str(counts[key]) for key in columns) + " |")
    return lines


def _method_notes(summary):
    window = summary["window"]
    coverage = summary["coverage"]
    return [
        f"原冻结历史窗口为 `[{window['cutoff']}, {window['end_exclusive']})`。全部 **{summary['users']}** "
        f"名用户保留，其中 **{summary['nonempty_truth_users']}** 人真值非空。扩展排序在读取已授权真值前封存。",
        "控制规则使用原六位小数特征、原候选位置及稳定并列次序。单项移除和单特征对照作用于"
        "确定性打分器。LLM 提示保持原样。混合方法保护传统顺序前 k 项，再按已保存 A0 顺序补齐，"
        "去重并保持十项均来自原 Top50。k=0 和 k=10 的排序逐用户核对原参考。",
        "八种混合配置中，对照端点同样列出，不按本窗口得分挑选 k。Agreement Gate 未用四月真值调参或计分。",
        "二元 nDCG@10 使用同一完整合资格真值 IDCG，Top50 外相关项仍计入。"
        "空真值用户记零并进入总体均值，分母一致。",
        f"宏平均覆盖率 {_number(coverage['macro_top50_recall_nonempty_truth'])}，"
        f"微平均覆盖率 {_number(coverage['micro_top50_recall'])}。池外相关用户–资产对 "
        f"{coverage['outside_top50_relevant_user_asset_pairs']}，非空真值且池内无相关项的用户 "
        f"{coverage['nonempty_truth_users_with_zero_in_pool_positives']} 人。"
        "Top50 oracle 差距为上界减方法分数。该上界适用于冻结池内排序。",
    ]


def render_report(summary):
    """Render the detailed aggregate report. The caller keeps it in private storage."""
    lines = [
        "# April300 冻结排序扩展结果", "",
        "**状态：已完成的同一历史窗口事后探索。**", "",
        *_method_notes(summary), "",
        *_original_table(summary),
        *_score_table(summary, "实验 A　确定性 Control 特征消融", FEATURE_VARIANTS),
        *_score_table(summary, "实验 B　Control 保护混合", CONTROL_VARIANTS),
        *_score_table(summary, "实验 C　Latest Buy 保护混合", LATEST_BUY_VARIANTS),
        "## 用户配对差值分布", "", *_contrast_table(summary), "",
        "## 实际排序变化", "",
        "候选池固定。下表在所有用户上统计原资产 ID 的 Top10 交集和实际排序变化。"
        "机器可读摘要另含两个人群的完整交集计数直方图。", "", *_ranking_table(summary), "",
        "## 误差诊断", "",
        "每种变体的对应传统参考为 Full Control 或 Latest Buy Top50。"
        "同一用户可出现在多个类别。代表案例选取冻结顺序中第一个符合条件的用户，仅存私有文件。", "",
        *_diagnostics(summary), "",
        "## 解释与下一步", "", *_interpretation(summary), "",
        "## 校验锚点", "", f"- 使用的规范化历史真值 SHA-256 `{summary['truth_sha256']}`。",
        "- 预先封存的变体定义、排名和源文件哈希见同目录完整性回执。",
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def render_supplement(summary):
    """Render a private HW3 Experiments/Discussion supplement without modifying the earlier draft."""
    lines = [
        "# HW3 Experiments / Discussion 补充草稿", "",
        "**实验状态：已完成的四月历史事后探索。** 与原始 Session 3 研究结果并列保留。"
        "原始证据来自已封存的 April300 推理和独立历史评分。"
        "[原始历史评分审查记录](https://github.com/chenfengru/FAR-Trans-LLM-Recommendation/pull/28)", "",
        "## Experiments", "", *_method_notes(summary), "",
        *_original_table(summary),
        *_score_table(summary, "实验 A　特征消融", FEATURE_VARIANTS),
        *_score_table(summary, "实验 B　Control 保护混合", CONTROL_VARIANTS),
        *_score_table(summary, "实验 C　最新买入保护混合", LATEST_BUY_VARIANTS),
        "完整配对分布、候选交集和错误诊断见同目录私有 `REPORT.md`。", "",
        "## Discussion", "", *_interpretation(summary), "",
        "本补充稿由已校验的聚合数据生成，不含用户 ID、资产 ID 或逐用户结果。"
        "原始主比较和 ID 绑定消融维持原有解释范围。"
        "撰写者应在提交前独立手算一例并确认页数，保留真实 AI 使用记录。",
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")
