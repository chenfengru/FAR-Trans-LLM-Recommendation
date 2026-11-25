"""Render an aggregate-only Chinese report from independently checked scores."""

from hw3.analysis.april300_accuracy_handoff import PAPER_LABELS


POPULATIONS = (("all_users", "全部用户"), ("nonempty_truth", "非空真值用户"))
COMPARISONS = (
    ("llm_a0_minus_control", "LLM A0 − 匹配 Control"),
    ("llm_a1_minus_llm_a0", "LLM A1 − LLM A0"),
    ("llm_a0_minus_candidate_order", "LLM A0 − 候选顺序"),
    ("llm_a1_minus_candidate_order", "LLM A1 − 候选顺序"),
    ("starter_popularity_top50_minus_starter_popularity_unrestricted", "Popularity Top50 − 全域"),
    ("starter_cbf_top50_minus_starter_cbf_unrestricted", "CBF Top50 − 全域"),
    ("starter_latest_buy_top50_minus_starter_latest_buy_unrestricted", "Latest Buy Top50 − 全域"),
    ("starter_latest_buy_or_sell_top50_minus_starter_latest_buy_or_sell_unrestricted", "Latest Buy or Sell Top50 − 全域"),
)
CASES = {
    "empty_truth": "无合资格未来买入",
    "positives_outside_top50": "至少有一个真实相关资产在 Top50 外",
    "retrieval_limited_zero_in_pool": "真值非空且池内相关资产为零",
    "served_ranking_below_top50_oracle": "至少一个实际送达排序低于 Top50 oracle",
    "valid_model_ranking_below_top50_oracle": "至少一个有效模型排序低于 Top50 oracle",
    "same_served_ranking": "两臂实际送达顺序完全一致",
    "same_valid_model_ranking": "两臂均有效且顺序完全一致",
    "changed_ranking_same_ndcg": "实际送达顺序有变化，nDCG 相同",
    "a1_higher_ndcg": "A1 的 nDCG 较高",
    "a1_lower_ndcg": "A1 的 nDCG 较低",
    "invalid_model_output": "非运行错误导致的原始输出无效",
    "operational_failure": "运行错误",
    "interrupted_reservation": "中断后封存为未知完成的预留槽位",
    "control_fallback": "使用匹配 Control 回退",
}


def _number(value, places=4):
    return "—" if value is None else f"{value:.{places}f}"


def _percent(value):
    return "—" if value is None else f"{value:.2%}"


def _seconds(value):
    if isinstance(value, dict):
        value = value["elapsed_seconds"]
    return _number(value, 3)


def render_report(summary):
    """Format only aggregate fields. User-level evidence stays in private sidecars."""
    users = summary["users"]
    nonempty = summary["nonempty_truth_users"]
    window = summary["window"]
    inference = summary["actual_inference_runtime"]
    runtime = summary["evaluation_runtime"]
    lines = [
        "# April300 历史准确性与 ID-Swap 分析", "",
        f"预检状态 **{summary['preflight']}**。本报告使用已封存的预测与单独授权的"
        f"历史评估窗口 `[{window['cutoff']}, {window['end_exclusive']})`。",
        f"冻结配对用户 **{users}** 人，其中 **{nonempty}** 人拥有合资格的非空真值。",
        "四月样本属于历史实验。正式课程 Leaderboard、隐藏数据和最终测试均未使用。",
        f"评估代码版本 `{summary['source_revision']}`。",
        f"历史真值访问依据已核验的[单独授权记录]({summary['authorization_reference']})。", "",
        "## 方法与实测准确性", "",
        "匹配 Control 使用冻结的原始资产 ID 列表，候选顺序控制直接取冻结 Top50 的前十项。"
        "A0 保留身份绑定，A1 使用 seed 3101 的别名置换，两臂共享候选、特征和设置。"
        "Starter 四种基线分别在全域和冻结 Top50 中执行，保留原评分、时间及并列规则。"
        "原 Starter 的 Latest Buy or Sell 会考虑所有符合其筛选规则的历史事件类型。",
        "全部方法共享相同用户及二元 Buy 真值。各用户的 IDCG 使用其整个合资格资产域的真值，"
        "包含 Top50 外的相关项。空真值用户按零计入总体平均，非空真值子集单列。"
        "表格保留四位小数，私有 JSON 保存未舍入的值。", "",
        "| 方法 | 全部用户 nDCG@10 | 非空真值 nDCG@10 | 非空真值人数 | 运行错误 | 回退 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in PAPER_LABELS.items():
        value = summary["methods"][key]
        failures = summary["per_method_failures"][key]
        lines.append(f"| {label} | {_number(value['ndcg_at_10_all_users'])} | "
                     f"{_number(value['ndcg_at_10_nonempty'])} | {nonempty} | "
                     f"{failures['operational_errors']} | {failures['control_fallbacks']} |")
    lines.extend([
        "",
        f"所有方法的独立评分与 Starter 原评分逐用户核对，最大绝对差为 "
        f"`{summary['maximum_starter_evaluator_score_difference']:.17g}`。"
        f"完整合资格 IDCG@10 均值为全体 {_number(summary['full_eligible_idcg_at_10']['mean_all_users'])}、"
        f"非空真值 {_number(summary['full_eligible_idcg_at_10']['mean_nonempty_truth'])}。", "",
        "## 主比较与配对消融", "",
        "主比较是 A0 减匹配 Control；聚焦消融是 A1 减 A0。每个差值对应一名用户。"
        "候选受限差值按同一 Starter 方法取 Top50 减全域，两个版本共享同一真值分母。",
        "",
        "| 对比 | 人群 | n | 均值 | 最小值 | Q1 | 中位数 | Q3 | 最大值 | 正 / 负 / 零 |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |",
    ])
    for key, title in COMPARISONS:
        for population, group in POPULATIONS:
            row = summary["paired_differences"][key][population]
            values = " | ".join(_number(row[name]) for name in
                                ("mean_difference", "minimum", "q1", "median", "q3", "maximum"))
            lines.append(f"| {title} | {group} | {row['n']} | {values} | "
                         f"{row['positive']} / {row['negative']} / {row['zero']} |")

    lines.extend(["", "### A1 − A0 的配对不确定性", "",
                  "按预设方案对用户配对有放回重抽样，报告 95% 百分位区间。"
                  "非空子集保留同一分组中的完整配对。主比较 A0 − Control 报告描述性分布。", "",
                  "| 人群 | n | B | seed | A1−A0 均值 | 95% 区间 |",
                  "| --- | ---: | ---: | ---: | ---: | --- |"])
    for population, group in POPULATIONS:
        row = summary["a1_minus_a0_paired_bootstrap"][population]
        interval = row["ci95_percentile"]
        rendered = f"[{_number(interval[0])}, {_number(interval[1])}]" if interval else "—"
        lines.append(f"| {group} | {row['users']} | {row['resamples_requested']} | {row['seed']} | "
                     f"{_number(row['mean_difference'])} | {rendered} |")

    validity = summary["raw_validity"]
    transitions = validity["validity_transitions_a0_to_a1"]
    rankings = summary["both_raw_valid_rankings"]
    lines.extend([
        "",
        f"两臂均有有效模型输出的用户共 **{rankings['users']}** 人，"
        f"原资产 ID 平均 Overlap@10 为 **{_number(rankings['mean_overlap_at_10'], 6)}**，"
        f"顺序完全一致的比例为 **{_percent(rankings['exact_order_agreement_rate'])}**。"
        "一致性和准确性分别回答排序敏感性与历史购买相关性的不同问题。", "",
        "## 候选覆盖与 Top50 上界", "",
        "| 指标 | 结果 |", "| --- | ---: |",
    ])
    coverage = summary["coverage"]
    for label, name in (
        ("空真值用户", "empty_truth_users"),
        ("池内相关项为零的全部用户", "users_with_zero_in_pool_positives"),
        ("池内相关项为零且真值非空的用户", "nonempty_truth_users_with_zero_in_pool_positives"),
        ("全部合资格相关用户–资产对", "eligible_relevant_user_asset_pairs"),
        ("Top50 内相关用户–资产对", "in_top50_relevant_user_asset_pairs"),
        ("Top50 外相关用户–资产对", "outside_top50_relevant_user_asset_pairs"),
    ):
        lines.append(f"| {label} | {coverage[name]} |")
    for label, name in (("非空用户宏平均覆盖率", "macro_top50_recall_nonempty_truth"),
                        ("合资格相关对微平均覆盖率", "micro_top50_recall")):
        lines.append(f"| {label} | {_percent(coverage[name])} |")
    for label, name in (("Top50 oracle nDCG@10（全部用户）", "oracle_top50_ndcg_at_10_all_users"),
                        ("Top50 oracle nDCG@10（非空真值）", "oracle_top50_ndcg_at_10_nonempty_truth")):
        lines.append(f"| {label} | {_number(coverage[name])} |")
    lines.extend([
        "",
        "Oracle 把池内已知相关资产优先排到前十，仍以完整合资格真值计算 IDCG。"
        "该上界适用于候选池受限的八个方法，四个全域 Starter 方法可以取回池外的相关资产。"
        "池内没有相关资产时，重排无法补救检索；池内有相关资产而送达排序低于 oracle 时，"
        "区分有效模型排序不足与失败后由 Control 送达的结果。", "",
        "## 原始有效性、运行失败与诊断", "",
        "| 臂 | 原始有效 | 原生 EOS 结束 | 返回 | 截断 | 运行错误 | Control 回退 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for arm, row in summary["native_counts"].items():
        lines.append(f"| {arm} | {row['raw_valid']} | {row['native_complete']} | {row['status_returned']} | "
                     f"{row['status_truncated']} | {row['status_error']} | {row['control_fallback']} |")
    lines.extend([
        "",
        f"A0→A1 有效性转移为有效→有效 {transitions['valid_valid']}，"
        f"有效→无效 {transitions['valid_invalid']}，无效→有效 {transitions['invalid_valid']}，"
        f"无效→无效 {transitions['invalid_invalid']}。两侧精确 McNemar p = "
        f"{_number(validity['two_sided_p_value'], 6)}。",
    ])
    for arm, categories in summary["strict_invalid_output_categories"].items():
        text = "、".join(f"`{key}` × {count}" for key, count in sorted(categories.items())) or "无"
        lines.append(f"{arm} 的严格解析失败类别（与运行错误分列）为 {text}。")
    interrupted = summary["native_counts"]["A1"]["interrupted_completion_unknown_no_retry"]
    lines.extend([
        f"A1 有 {interrupted} 个低电量中断后保留证据的槽位。该槽按原资产 ID 的 Control 计分，"
        "用户继续进入全部配对分母。回退用户的 A1 得分等于该用户的 Control 得分。"
        "现有数据支持对实际送达排序的比较，未知完成槽位的模型反事实无法估计。", "",
        "诊断类别可重叠。每类采用冻结顺序中第一个符合条件的用户作为私有示例，"
        "不根据效果大小选取，示例不进入本报告。", "",
        "| 诊断类别 | 用户数 |", "| --- | ---: |",
    ])
    for key, label in CASES.items():
        lines.append(f"| {label} | {summary['case_counts'].get(key, 0)} |")

    lines.extend([
        "", "## 实测耗时与来源边界", "",
        f"- 原推理模型快照 `{inference['model_revision']}`，封存 {inference['slots_sealed']} 槽。"
        f"首次运行 {_seconds(inference['initial'])} 秒，同一运行恢复段 {_seconds(inference['resumed'])} 秒，"
        f"合计 {_seconds(inference['active_seconds'])} 秒。该运行计时包含启动与写盘开销，"
        "中断等待时间独立于两段测量。",
        f"- 本次真值构建 {_seconds(runtime['truth_seconds'])} 秒，八种 Starter 排序合计 "
        f"{_seconds(runtime['baseline_generation_seconds'])} 秒，所有方法评分与核对合计 "
        f"{_seconds(runtime['scoring_seconds'])} 秒。以上按阶段汇总实测，"
        "未分项计量的耗时不作分摊。", "",
    ])
    for arm, durations in inference.get("by_arm", {}).items():
        lines.append(f"- {arm} 记录了 {durations['reported_slot_times']} 槽的 worker 耗时，"
                     f"合计 {_seconds(durations['sum_slot_seconds'])} 秒。")
    for phase, worker in inference["workers"].items():
        lines.append(f"- {phase} worker 模型加载 {_seconds(worker['model_load_seconds'])} 秒。")
    lines.extend([
        "", "### 解释与限制", "",
        "四月实验用固定 cohort 和候选池，把有效模型输出的排序敏感性与历史购买准确性分开报告。"
        "精确 McNemar 检验描述有效性变化；配对 nDCG 区间为既定的探索性不确定性分析。"
        "操作性中断不应归因为 ID 绑定变化。一次冻结置换、少量非空真值、单一历史窗口、"
        "候选覆盖有限及既有历史数据接触都会限制外推。保留原配置与全部用户，"
        "本次结果不用于事后挑选替代模型、随机种子或实验臂。",
        "",
        "跨平台历史来源的严格比较曾因保存系统的原始源码换行字节差异而拒绝。"
        "已封存排序与特征的逐条核验独立通过，来源限制继续披露。"
        "本报告的购买相关性只适用于获准历史四月窗口，不能代表盈利能力、因果投资效果或正式课程排名。",
        "", "### 校验锚点", "",
        f"- 规范化真值 SHA-256 `{summary['truth_sha256']}`。",
    ])
    for key in ("inputs", "native", "normalized", "contract"):
        lines.append(f"- 封存预测 {key} SHA-256 `{summary['prediction_pins'][key]}`。")
    return ("\n".join(lines) + "\n").encode("utf-8")
