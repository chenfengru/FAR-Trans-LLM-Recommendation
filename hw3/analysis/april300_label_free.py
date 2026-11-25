"""Verify the sealed April300 run and analyze paired saved rankings locally."""

import argparse
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from hw3.evaluation import checks


ROOT = Path(__file__).resolve().parents[2]
MODULES = (
    "hw3/analysis/april300_label_free.py",
    "hw3/analysis/april300_integrity.py",
    "hw3/analysis/label_free_metrics.py",
)
MODEL_PACKAGES = {"mlx", "mlx_lm", "transformers", "torch", "huggingface_hub"}
BLOCKED_SUFFIXES = {".csv", ".tsv", ".parquet", ".npz", ".safetensors", ".gguf", ".pt", ".pth"}
BLOCKED_COMPONENTS = {"truth", "labels", "ground_truth", "outcomes", "official-final", "official_final"}
READ_ONLY_GIT = {"check-ignore", "ls-files", "rev-parse", "show"}
PAIRED_PARAMETERS = {
    "unit": "user",
    "candidate_count": 50,
    "k": 10,
    "a0": "identity",
    "a1_permutation_seed": 3101,
    "raw_validity_population": "all 300 paired users",
    "raw_validity_test": "two-sided exact paired McNemar, doubled smaller binomial tail",
    "direction": "A1 minus A0",
    "ranking_population": "both-raw-valid users; original asset IDs after arm-specific inverse mapping",
    "fallback_sensitivity_population": "all 300 paired users; original asset-ID Control when invalid",
    "rank_delta": "A1 one-based position minus A0 one-based position, shared assets only",
    "top10_membership_changes": "entry and exit counts separately; symmetric difference is their sum",
    "ranking_uncertainty_intervals": False,
    "labels_used": False,
    "model_calls": 0,
}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args], text=True).strip()


def read_only_guard(destination):
    """Block model/data/network use and protect all original evidence during the CLI run."""
    def check_write(value):
        if not Path(os.fsdecode(value)).resolve().is_relative_to(destination):
            raise PermissionError("Write outside the fresh analysis directory")

    def hook(event, args):
        if event == "import" and args[0].split(".")[0] in MODEL_PACKAGES:
            raise PermissionError("Model framework import forbidden")
        if event.startswith("socket.") or event in {"os.system", "os.posix_spawn"}:
            raise PermissionError("Network and shell execution forbidden")
        if event == "subprocess.Popen":
            program, argv = args[:2]
            words = list(argv[1:]) if isinstance(argv, (list, tuple)) else []
            while words and words[0] == "-C" and len(words) >= 2:
                del words[:2]
            known_git_read = bool(words) and (words[0] in READ_ONLY_GIT or words[:2] == ["worktree", "list"])
            if Path(os.fsdecode(program)).name != "git" or not known_git_read:
                raise PermissionError("Only read-only Git subprocesses are permitted")
        if event == "open" and isinstance(args[0], (str, bytes)):
            path = Path(os.fsdecode(args[0]))
            if path.suffix.lower() in BLOCKED_SUFFIXES or any(
                part.lower() in BLOCKED_COMPONENTS
                or Path(part.lower()).stem in BLOCKED_COMPONENTS for part in path.parts
            ):
                raise PermissionError("Model, dataset or outcome file forbidden")
            if args[2] & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND):
                check_write(args[0])
        if event in {"os.remove", "os.rmdir", "os.mkdir", "os.chmod", "os.chown", "os.utime"}:
            check_write(args[0])
        if event in {"os.rename", "os.link", "os.symlink"}:
            for name in args[:2]:
                check_write(name)
    return hook


def percent(value):
    return "未定义（无对应样本）" if value is None else f"{100 * value:.2f}%"


def format_optional_number(value, places):
    """Keep undefined aggregate metrics undefined rather than inventing a zero."""
    return "未定义（无对应样本）" if value is None else f"{value:.{places}f}"


def distribution(mapping):
    return "、".join(f"{bucket}: {count}" for bucket, count in mapping.items())


def test_results(log):
    results = [checks.loads(line.removeprefix(b"TEST_RESULT "))
               for line in log.splitlines() if line.startswith(b"TEST_RESULT ")]
    for item in results:
        checks.fields(item, ("group", "python", "tests", "failures", "errors", "skipped"), "test summary")
        checks.require(item["group"] in {"new", "existing"} and item["python"] in {"3.10.11", "3.12.12"}
                       and type(item["tests"]) is int and item["tests"] > 0
                       and (item["failures"], item["errors"], item["skipped"]) == (0, 0, 0),
                       "Reported synthetic suite did not pass cleanly")
    return results


def chinese_report(summary):
    validity = summary["validity"]
    ranking = summary["both_raw_valid_ranking"]
    sensitivity = summary["fallback_inclusive_ranking_descriptive"]
    transitions = validity["transitions_a0_to_a1"]
    movement = ranking["rank_movement"]
    tested = validity["exact_mcnemar"]
    lines = [
        "# April300 无标签分析",
        "",
        "使用同一封存运行的 300 个用户配对和 600 个槽位。A0 为原始绑定，A1 为种子 3101 的标识置换。"
        "两臂保持候选位置、特征、提示结构和生成设置一致；有效输出经各自映射还原为原始资产 ID。",
        "",
        "## 工程核验",
        "",
        f"原始产物已定位并通过校验。清单含 {summary['sealed_evidence']['manifest_entries']} 项，"
        f"Journal 含 {summary['sealed_evidence']['journal_events']} 个事件，"
        f"共核验 {summary['sealed_evidence']['raw_spools']} 个 spool。"
        "独立审计复核了两臂路由、哈希链、原始资产回退和中断槽位的一次封存。"
        "原始文件在分析结束前再次校验。分析进程禁止模型框架导入、联网和访问标签文件。",
        "",
        f"分析提交 `{summary['analysis_source_revision']}`。",
        "",
    ]
    for row in summary["synthetic_test_results"]:
        group = {"new": "新增", "existing": "既有"}[row["group"]]
        lines.append(f"- CPython {row['python']}，{group}测试 {row['tests']} 项，失败、错误、跳过均为 0。")
    lines.extend([
        "",
        "## 全体用户的原始输出有效性",
        "",
        "| 组别 | 原始有效 | 原始无效 | 原生完整 | 截断 | 错误 | 超时 | 未知完成 | Control 回退 |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for arm, row in validity["by_arm"].items():
        status = row["native_status_counts"]
        lines.append(
            f"| {arm} | {row['raw_valid_count']} ({percent(row['raw_valid_rate'])}) "
            f"| {row['raw_invalid_count']} ({percent(row['raw_invalid_rate'])}) "
            f"| {row['native_complete_count']} ({percent(row['native_complete_rate'])}) "
            f"| {status.get('truncated', 0)} | {status.get('error', 0)} "
            f"| {row['timeout_count']} | {row['unknown_completion_count']} | {row['control_fallback_count']} |"
        )
    lines.extend([
        "",
        "| A0 → A1 | 用户数 |",
        "| --- | ---: |",
        f"| 有效 → 有效 | {transitions['valid_valid']} |",
        f"| 有效 → 无效 | {transitions['valid_invalid']} |",
        f"| 无效 → 有效 | {transitions['invalid_valid']} |",
        f"| 无效 → 无效 | {transitions['invalid_invalid']} |",
        "",
        f"A1 减 A0 的原始无效率为 {100 * validity['a1_minus_a0_raw_invalidity_rate']:+.4f} 个百分点。"
        f"双侧精确配对 McNemar 的 p 值为 {tested['two_sided_p_value']:.6g}"
        f"（{tested['discordant_pairs']} 个不一致配对）。",
        "",
        "中断的 A1 槽位保留在分母，并依据原始 spool 封存为操作错误 "
        "`interrupted_completion_unknown_no_retry`，使用原资产 ID Control 回退。"
        "该事件不计为标识绑定导致的 JSON 解析失败。",
        "",
    ])
    for arm, row in validity["by_arm"].items():
        reasons = row["native_error_reason_counts"]
        parser = row["strict_json_invalid_categories"]
        lines.extend([
            f"- {arm} 原生错误原因 {'，'.join(f'{k}={v}' for k, v in reasons.items()) or '无'}；"
            f"严格 JSON 无效类别 {'，'.join(f'{k}={v}' for k, v in parser.items()) or '无'}。",
        ])
    lines.extend([
        "",
        "## 双臂均原始有效的排序一致性",
        "",
        f"样本为 {ranking['users']}/{validity['users']}（{percent(ranking['fraction_of_all_users'])}）。",
        "",
        "| 指标 | 结果 |",
        "| --- | ---: |",
        f"| 平均 Asset Overlap@10 | {format_optional_number(ranking['mean_asset_overlap_at_10'], 6)} |",
        f"| 中位 Asset Overlap@10 | {format_optional_number(ranking['median_asset_overlap_at_10'], 6)} |",
        f"| Top10 完全同序 | {ranking['exact_order_count']}/{ranking['users']}（{percent(ranking['exact_order_rate'])}） |",
        f"| Top1 相同 | {ranking['top1_agreement_count']}/{ranking['users']}（{percent(ranking['top1_agreement_rate'])}） |",
        f"| 平均同位率 | {percent(ranking['mean_same_position_rate'])} |",
        "",
        f"- 交集资产数（0–10） {distribution(ranking['overlap_count_distribution'])}。",
        f"- 同位置数（0–10） {distribution(ranking['same_position_count_distribution'])}。",
        f"- A1 新进入数（0–10） {distribution(ranking['entering_count_distribution'])}。",
        f"- A1 移出数（0–10） {distribution(ranking['leaving_count_distribution'])}。",
        f"- 两集合对称差大小（进入与移出合计） {distribution(ranking['symmetric_difference_count_distribution'])}。",
        f"- 共同资产的有符号位次变化（A1 减 A0，正数表示后移） {distribution(movement['signed_position_delta_distribution'])}。",
        f"- 共同资产的绝对位移（0–9） {distribution(movement['absolute_position_delta_distribution'])}。",
        f"- {movement['users_with_shared_assets']} 个用户共有 {movement['shared_assets']} 项共同资产观测。"
        + (
            f"这些资产的平均绝对位移为 {format_optional_number(movement['mean_absolute_positions'], 3)} 位，"
            f"中位数为 {format_optional_number(movement['median_absolute_positions'], 3)} 位；"
            f"先对各有共同资产的用户取均值，再等权汇总为 "
            f"{format_optional_number(movement['mean_user_absolute_positions'], 3)} 位。"
            if movement["shared_assets"]
            else "没有可比较的共同资产；位次变化相关均值和中位数未定义。"
        ),
        "",
        "## 含回退的描述性敏感性分析",
        "",
        f"全体 {sensitivity['users']} 个用户包含一次 Control 回退。"
        f"平均 Overlap@10 为 {format_optional_number(sensitivity['mean_asset_overlap_at_10'], 6)}，"
        f"Top10 完全同序 {sensitivity['exact_order_count']} 人，Top1 相同 {sensitivity['top1_agreement_count']} 人。"
        "排序敏感性结论以双臂均原始有效的样本为准。",
        "",
        "## 解读与边界",
        "",
        "在固定这批用户、候选、模型、提示结构、生成设置和单一 A1 置换的条件下，原资产 ID 排名的变化"
        "显示出对标识绑定的敏感性。按用户配对；共同资产位移计数仅作描述，"
        "每个资产位置不作为独立推断样本。此次只有一个原始有效性的异向配对，原因是执行中断。"
        "McNemar 结果不能建立有效性等价。排序变化也不能断定推荐变得更准确或更差。",
        "",
        "本节可以作为 April300 的无标签排序分析。历史四月真值与 nDCG 仍需单独授权；"
        "授权后应先验证独立真值构建的来源、时间窗、用户与资格范围及封存预测哈希，"
        "再在完整配对上运行固定的独立评分器。正式最终评测数据不在这一范围内。",
        "",
    ])
    return "\n".join(lines).encode("utf-8")


def save(destination, name, content):
    with (destination / name).open("xb") as stream:
        stream.write(content)
        stream.flush()
        os.fsync(stream.fileno())


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-log", type=Path, help="Optional saved log of the executed synthetic test suites")
    args = parser.parse_args(argv)
    checks.require(not sys.flags.optimize and all(os.environ.get(k) == v for k, v in {
        "PYTHONHASHSEED": "0", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
    }.items()), "Use fresh unoptimized offline seed-0 Python")
    checks.require(not MODEL_PACKAGES & sys.modules.keys(), "A model framework is already loaded")
    output_root = ROOT / "outputs"
    checks.require(output_root.resolve() == output_root and not output_root.is_symlink(), "Unexpected outputs root")
    git("check-ignore", "--", "outputs/april300-label-free-probe/summary.json")
    output_root.mkdir(exist_ok=True, mode=0o700)
    destination = Path(tempfile.mkdtemp(prefix="april300-label-free-", dir=output_root))
    previous_mask = os.umask(0o077)
    try:
        sys.addaudithook(read_only_guard(destination))
        from hw3.analysis.april300_integrity import verify_april300
        from hw3.analysis.label_free_metrics import analyze

        revision = git("rev-parse", "HEAD")
        source_hashes = {name: checks.sha((ROOT / name).read_bytes()) for name in MODULES}
        verified = verify_april300(ROOT)
        statistics, per_user = analyze(verified.inputs, verified.normalized, verified.native)
        checks.require(statistics["validity"]["users"] == 300, "Frozen validity denominator differs")
        checks.require(not MODEL_PACKAGES & sys.modules.keys(), "Unexpected model framework loaded")
        log = args.test_log.read_bytes() if args.test_log else b"No external synthetic test log supplied.\n"
        executed_tests = test_results(log)
        if args.test_log:
            checks.require(bool(executed_tests), "A supplied test log requires verified test-result entries")

        result = {**statistics, "schema": "hw3-april300-label-free-analysis-v1",
                  "analysis_parameters": PAIRED_PARAMETERS,
                  "analysis_source_revision": revision, "python": sys.version, "pythonhashseed": "0",
                  "test_log_sha256": checks.sha(log), "synthetic_test_results": executed_tests,
                  "sealed_evidence": {
                      "manifest_entries": verified.receipt["receipt_manifest_entries"],
                      "journal_events": verified.receipt["journal_event_count"],
                      "raw_spools": verified.receipt["raw_spool_count"],
                      "sha256": verified.receipt["verified_sha256"],
                  },
                  "integrity_status": "PASS"}
        report = chinese_report(result)
        files = {"summary.json": checks.canonical(result), "REPORT.md": report,
                 "per_user_private.json": checks.canonical(per_user), "test-log.txt": log}
        verified.verify_unchanged()
        checks.require(source_hashes == {n: checks.sha((ROOT / n).read_bytes()) for n in MODULES},
                       "Analysis source changed mid-run")
        receipt = {**verified.receipt, "verification_status": "PASS", "original_bytes_unchanged": True,
                   "analysis_source_revision": revision, "analysis_source_hashes": source_hashes,
                   "analysis_script_sha256": source_hashes[MODULES[0]], "model_calls": 0,
                   "labels_accessed": False, "outbound_network_access": False, "read_only_guard": True,
                   "analysis_files_sha256": {name: checks.sha(data) for name, data in files.items()}}
        files["integrity-receipt.json"] = checks.canonical(receipt)
        for name in (*files, "SHA256SUMS"):
            git("check-ignore", "--", str(destination / name))
        checks.require(not git("ls-files", "--", str(destination)), "Analysis directory is tracked")
        for name, data in files.items():
            save(destination, name, data)
        save(destination, "SHA256SUMS", "".join(
            f"{checks.sha(data)}  {name}\n" for name, data in sorted(files.items())
        ).encode("ascii"))
    finally:
        os.umask(previous_mask)
    print(f"Verified 300 pairs and wrote aggregate and private analysis artifacts to {destination}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
