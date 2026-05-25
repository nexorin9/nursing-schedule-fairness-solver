"""CLI 主入口

护理排班CP-SAT公平求解器命令行工具。
"""
import argparse
import sys
import json
from pathlib import Path

from .data_simulator import load_nurses, load_shifts, load_constraints
from .cp_sat_engine import CpSatEngine
from .solver import CpSolver
from .report_generator import ReportGenerator
from .conflict_explainer import ConflictExplainer
from .exporter import export_weekly_schedule_csv, export_statistics_csv
from .history_loader import load_historical_schedule, load_historical_holiday_assignments
from .config_loader import load_config, merge_cli_and_config


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        prog="nurse-scheduler",
        description="护理排班CP-SAT公平求解器 - 秒级输出多人认可的排班方案",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 使用示例数据运行
  python -m src.cli --nurses-data data/nurses_sample.json \\
                    --shifts-data data/shifts_sample.json \\
                    --constraints-data data/constraints_sample.json

  # 指定求解超时并导出CSV
  python -m src.cli --nurses-data data/nurses_sample.json \\
                    --shifts-data data/shifts_sample.json \\
                    --constraints-data data/constraints_sample.json \\
                    --max-seconds 60 --export-csv output/schedule.csv

  # 显示详细输出
  python -m src.cli --nurses-data data/nurses_sample.json \\
                    --shifts-data data/shifts_sample.json \\
                    --constraints-data data/constraints_sample.json \\
                    --verbose
        """
    )

    # 数据文件参数
    parser.add_argument(
        "--nurses-data",
        type=str,
        default=None,
        help="护士数据 JSON 文件路径"
    )
    parser.add_argument(
        "--shifts-data",
        type=str,
        default=None,
        help="班次数据 JSON 文件路径"
    )
    parser.add_argument(
        "--constraints-data",
        type=str,
        default=None,
        help="约束配置 JSON 文件路径"
    )

    # 输出参数
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="输出文件路径（保留，未使用）"
    )
    parser.add_argument(
        "--export-csv",
        type=str,
        default=None,
        help="导出 CSV 文件路径"
    )
    parser.add_argument(
        "--export-stats-csv",
        type=str,
        default=None,
        help="导出统计 CSV 文件路径"
    )

    # 求解参数
    parser.add_argument(
        "--max-seconds",
        type=int,
        default=30,
        help="最大求解时间（秒），默认30"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="显示详细输出"
    )
    parser.add_argument(
        "--history",
        type=str,
        default=None,
        help="历史排班 CSV 文件路径（用于节假日轮转约束）"
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="JSON 配置文件路径（所有参数可通过配置文件设置）"
    )

    # 版本信息
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s 1.0.0"
    )

    args = parser.parse_args()

    # 如果提供了配置文件，先加载配置文件
    config = {}
    if args.config and Path(args.config).exists():
        try:
            config = load_config(args.config)
            if args.verbose:
                print(f"已加载配置文件: {args.config}")
        except Exception as e:
            print(f"加载配置文件失败: {e}", file=sys.stderr)
            sys.exit(1)

    # 合并 CLI 参数和配置文件（CLI 优先）
    merged_args = merge_cli_and_config(vars(args), config)

    # 获取数据文件路径（优先使用 CLI 参数）
    nurses_data = merged_args.get("nurses_data")
    shifts_data = merged_args.get("shifts_data")
    constraints_data = merged_args.get("constraints_data")

    # 如果配置文件中有数据文件路径但 CLI 没有提供，使用配置文件中的
    if not nurses_data and "nurses_data" in config:
        nurses_data = config["nurses_data"]
    if not shifts_data and "shifts_data" in config:
        shifts_data = config["shifts_data"]
    if not constraints_data and "constraints_data" in config:
        constraints_data = config["constraints_data"]
    elif not constraints_data and "constraints" in config:
        # 使用内联约束配置（暂不支持）
        pass

    # 验证文件存在
    missing_files = []
    if not nurses_data or not Path(nurses_data).exists():
        missing_files.append(nurses_data or "nurses_data")
    if not shifts_data or not Path(shifts_data).exists():
        missing_files.append(shifts_data or "shifts_data")
    if not constraints_data or not Path(constraints_data).exists():
        missing_files.append(constraints_data or "constraints_data")

    if missing_files:
        print(f"错误：找不到以下文件: {', '.join(f for f in missing_files if f)}", file=sys.stderr)
        sys.exit(1)

    # 加载数据
    if merged_args.get("verbose"):
        print("正在加载数据...")

    nurses = load_nurses(nurses_data)
    shifts = load_shifts(shifts_data)
    constraints = load_constraints(constraints_data)

    if merged_args.get("verbose"):
        print(f"已加载 {len(nurses)} 名护士、{len(shifts)} 个班次")

    # 创建 CP-SAT 引擎
    if merged_args.get("verbose"):
        print("正在建模约束...")

    engine = CpSatEngine(nurses, shifts, constraints)

    # 添加年资公平约束
    engine.seniority_fairness_constraint(max_gap=constraints.max_seniority_gap)

    # 添加偏好软约束
    engine.preference_soft_constraint(penalty_weight=1)

    # 添加节假日轮转约束
    engine.holiday_rotation_constraint()

    # 如果提供了历史数据，应用节假日轮转历史约束
    historical_holiday_assignments = None
    if args.history and Path(args.history).exists():
        try:
            historical_holiday_assignments = load_historical_holiday_assignments(
                args.history,
                constraints.holidays
            )
            if args.verbose:
                print(f"已加载历史节假日数据，包含 {len(historical_holiday_assignments)} 个节假日")
        except Exception as e:
            if args.verbose:
                print(f"加载历史数据失败: {e}")

    # 创建求解器
    solver = CpSolver(engine)

    # 执行求解
    if merged_args.get("verbose"):
        print(f"正在求解（超时 {merged_args.get('max_seconds', 30)} 秒）...")

    response = solver.solve(max_seconds=merged_args.get("max_seconds", 30))

    # 生成报告
    report_gen = ReportGenerator(solver)
    conflict_exp = ConflictExplainer(solver)

    # 输出彩色报告
    report_gen.print_report()

    # 输出冲突说明
    if merged_args.get("verbose"):
        print("\n" + "=" * 60)
        print("约束冲突说明")
        print("=" * 60)

    narrative = conflict_exp.generate_conflict_narrative()
    if narrative:
        print("\n" + narrative)

    # 导出 CSV
    if args.export_csv:
        try:
            export_weekly_schedule_csv(solver, args.export_csv)
            print(f"\n周班表已导出到: {args.export_csv}")
        except Exception as e:
            print(f"导出周班表失败: {e}", file=sys.stderr)

    if args.export_stats_csv:
        try:
            export_statistics_csv(solver, args.export_stats_csv)
            print(f"统计信息已导出到: {args.export_stats_csv}")
        except Exception as e:
            print(f"导出统计信息失败: {e}", file=sys.stderr)

    # 返回适当的退出码
    if response.status in ("OPTIMAL", "FEASIBLE"):
        sys.exit(0)
    elif response.status == "INFEASIBLE":
        print("\n错误：约束条件无解，请调整约束参数", file=sys.stderr)
        sys.exit(2)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()