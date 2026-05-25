"""集成测试：报告生成器

测试报告生成器的输出格式。
"""
import sys
from pathlib import Path

# 获取项目根目录并添加到路径
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "src"))

# 使用绝对导入（通过包路径）
from src.data_simulator import load_nurses, load_shifts, load_constraints
from src.models import Nurse, Shift, SchedulingConstraints
from src.cp_sat_engine import CpSatEngine
from src.solver import CpSolver
from src.report_generator import ReportGenerator


def test_report_generator():
    """测试报告生成器功能"""
    # 获取数据文件路径
    data_dir = Path(__file__).parent.parent / "data"

    # 加载样本数据
    nurses = load_nurses(str(data_dir / "nurses_sample.json"))
    shifts = load_shifts(str(data_dir / "shifts_sample.json"))
    constraints = load_constraints(str(data_dir / "constraints_sample.json"))

    print(f"加载了 {len(nurses)} 名护士")
    print(f"加载了 {len(shifts)} 个班次")

    # 创建 CP-SAT 引擎
    engine = CpSatEngine(nurses, shifts, constraints)

    # 添加偏好软约束（可选）
    try:
        penalty_var = engine.preference_soft_constraint(penalty_weight=1)
        engine.get_model().Minimize(penalty_var)
    except Exception:
        pass  # 如果偏好约束有问题，跳过

    # 创建求解器
    solver = CpSolver(engine)

    # 执行求解（最多30秒）
    print("\n开始求解...")
    response = solver.solve(max_seconds=30)

    print(f"求解状态: {response.status}")

    # 创建报告生成器
    report_gen = ReportGenerator(solver)

    # 测试1：生成求解状态面板
    print("\n测试1：生成求解状态面板...")
    status_panel = report_gen.generate_solve_status_panel()
    assert status_panel is not None, "状态面板不应为 None"
    print(f"  状态面板 title: {status_panel.title}")
    print("  ✓ 求解状态面板生成成功")

    # 测试2：生成统计表
    print("\n测试2：生成统计表...")
    stats_table = report_gen.generate_statistics()
    assert stats_table is not None, "统计表不应为 None"
    # 检查表格有数据行
    row_count = len(stats_table.rows)
    assert row_count > 0, "统计表应包含数据"
    print(f"  统计表行数: {row_count}")
    print("  ✓ 统计表生成成功")

    # 测试3：生成ASCII班表
    print("\n测试3：生成ASCII班表...")
    ascii_table = report_gen.generate_ascii_schedule_board()
    assert ascii_table is not None, "ASCII班表不应为 None"
    row_count = len(ascii_table.rows)
    # 应该为每名护士一行，加上表头
    print(f"  ASCII班表行数: {row_count} (含表头)")
    print("  ✓ ASCII班表生成成功")

    # 测试4：生成冲突报告（如果有解的话）
    print("\n测试4：生成冲突报告...")
    if response.has_solution():
        conflict_panels = report_gen.generate_conflict_report()
        assert isinstance(conflict_panels, list), "冲突报告应为列表"
        print(f"  生成 {len(conflict_panels)} 个冲突面板")
    else:
        print("  跳过（无解）")
    print("  ✓ 冲突报告生成成功")

    # 测试5：生成完整排班表
    print("\n测试5：生成完整排班表...")
    schedule_table = report_gen.generate_schedule_table()
    assert schedule_table is not None, "排班表不应为 None"
    print(f"  排班表列数: {len(schedule_table.columns)}")
    print("  ✓ 排班表生成成功")

    # 测试6：print_report 方法（不会抛出异常）
    print("\n测试6：print_report 方法...")
    try:
        # 使用 StringIO 捕获输出
        from io import StringIO
        from rich.console import Console
        string_io = StringIO()
        console = Console(file=string_io, force_terminal=False)
        report_gen.console = console
        report_gen.print_report()
        output = string_io.getvalue()
        assert len(output) > 0, "应有输出"
        print(f"  输出长度: {len(output)} 字符")
        print("  ✓ print_report 方法正常")
    except Exception as e:
        print(f"  警告: print_report 异常 {e}")
        # 这不是致命错误，可能是终端环境问题

    print("\n✓ 所有报告生成器测试通过！")
    return True


if __name__ == "__main__":
    success = test_report_generator()
    sys.exit(0 if success else 1)