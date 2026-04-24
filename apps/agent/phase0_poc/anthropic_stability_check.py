"""
Phase 0 POC: Anthropic API 中国访问稳定性打卡

每小时调用一次 Anthropic API（默认 Haiku 最低成本），记录延迟、成功/失败、错误类型。
输出 CSV 日志，Phase 0 签字前分析 24 小时成功率与 P95 延迟。

对应 docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md §4 Phase 0。

使用:
    export ANTHROPIC_API_KEY=sk-ant-...
    python apps/agent/phase0_poc/anthropic_stability_check.py --duration 24 --interval 3600

参数:
    --duration  总运行时长（小时），默认 24
    --interval  打卡间隔（秒），默认 3600（= 1 小时）
    --model     使用的模型，默认 claude-haiku-4-5-20251001
    --output    输出 CSV 文件路径，默认 anthropic_stability_<timestamp>.csv

验收标准:
    - 成功率 ≥ 95%
    - P95 延迟 < 5s
"""
from __future__ import annotations

import os
import csv
import sys
import time
import argparse
import statistics
from datetime import datetime, timezone
from pathlib import Path

from langchain_anthropic import ChatAnthropic


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--duration", type=float, default=24.0, help="总运行时长（小时）")
    p.add_argument("--interval", type=int, default=3600, help="打卡间隔（秒）")
    p.add_argument("--model", default="claude-haiku-4-5-20251001")
    p.add_argument("--output", default=None)
    return p.parse_args()


def one_shot(llm: ChatAnthropic) -> tuple[bool, float, str]:
    """单次打卡，返回 (成功, 延迟秒, 错误信息)"""
    start = time.time()
    try:
        response = llm.invoke("Reply with 'ok'")
        elapsed = time.time() - start
        if not response.content:
            return False, elapsed, "empty response"
        return True, elapsed, ""
    except Exception as e:
        elapsed = time.time() - start
        return False, elapsed, f"{type(e).__name__}: {str(e)[:200]}"


def summarize(rows: list[dict]) -> None:
    if not rows:
        print("无数据")
        return

    total = len(rows)
    success_count = sum(1 for r in rows if r["success"])
    latencies = [float(r["latency_sec"]) for r in rows if r["success"]]

    print("\n" + "=" * 60)
    print("统计汇总")
    print("=" * 60)
    print(f"  总次数:     {total}")
    print(f"  成功率:     {success_count / total * 100:.1f}%")

    if latencies:
        latencies_sorted = sorted(latencies)
        p50 = statistics.median(latencies)
        p95_index = int(len(latencies_sorted) * 0.95)
        p95 = latencies_sorted[min(p95_index, len(latencies_sorted) - 1)]
        p99_index = int(len(latencies_sorted) * 0.99)
        p99 = latencies_sorted[min(p99_index, len(latencies_sorted) - 1)]
        print(f"  P50 延迟:   {p50:.2f}s")
        print(f"  P95 延迟:   {p95:.2f}s  {'✅' if p95 < 5 else '❌ (目标 < 5s)'}")
        print(f"  P99 延迟:   {p99:.2f}s")

    print(f"  成功率判定: {'✅' if success_count / total >= 0.95 else '❌ (目标 ≥ 95%)'}")


def main():
    args = parse_args()

    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ ANTHROPIC_API_KEY 未设置", file=sys.stderr)
        sys.exit(1)

    output_path = args.output
    if not output_path:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = f"anthropic_stability_{ts}.csv"

    output = Path(output_path)
    llm = ChatAnthropic(model=args.model)

    total_shots = int(args.duration * 3600 // args.interval)
    if total_shots < 1:
        total_shots = 1

    print(f"配置: model={args.model}, duration={args.duration}h, interval={args.interval}s")
    print(f"计划打卡 {total_shots} 次")
    print(f"输出文件: {output.resolve()}\n")

    rows: list[dict] = []

    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp_utc", "success", "latency_sec", "error"])

        for i in range(total_shots):
            success, latency, error = one_shot(llm)
            ts = datetime.now(timezone.utc).isoformat()
            row = {
                "timestamp_utc": ts,
                "success": success,
                "latency_sec": f"{latency:.2f}",
                "error": error,
            }
            writer.writerow([row["timestamp_utc"], row["success"], row["latency_sec"], row["error"]])
            f.flush()
            rows.append(row)

            status = "✅" if success else "❌"
            err_preview = f" {error[:60]}" if error else ""
            print(f"[{ts}] shot #{i + 1}/{total_shots} {status} latency={latency:.2f}s{err_preview}")

            if i < total_shots - 1:
                time.sleep(args.interval)

    summarize(rows)
    print(f"\n日志: {output.resolve()}")


if __name__ == "__main__":
    main()
