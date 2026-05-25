# 护理排班CP-SAT公平求解器

将护理排班约束（年资权重、个人申请、夜班上限、连续上班限制）建模为CP-SAT问题，秒级输出多人认可的排班方案，输出「谁为什么拿到了不想要的班」的约束冲突说明，CLI工具供护士长直接使用。

## 技术栈

- Python（OR-Tools CP-SAT）
- Rich（彩色输出）

## 功能特性

- **CP-SAT约束求解**：使用Google OR-Tools CP-SAT求解器处理复杂排班约束
- **多维度约束建模**：
  - 年资权重公平约束（防止老护士吃亏）
  - 个人班次偏好（软约束，尽量满足）
  - 夜班上限控制
  - 连续上班天数限制
  - 节假日轮转公平（同一护士不能连续N年在同一节日值班）
  - 多班组协同排班模式
- **约束冲突说明**：自动生成「谁为什么拿到了不想要的班」的中文解释
- **彩色CLI报告**：使用Rich库输出的美观易读的排班表
- **CSV导出**：支持导出周班表供打印使用
- **历史排班数据导入**：支持导入历史排班记录，用于节假日轮转约束
- **敏感性分析**：分析约束放松对求解时间和解质量的影响
- **JSON配置文件支持**：可通过JSON配置文件设置所有参数

## 安装

```bash
pip install -r requirements.txt
```

## 使用方法

```bash
# 使用示例数据运行
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json

# 导出CSV
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --export-csv output/schedule.csv

# 自定义求解超时时间
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --max-seconds 60

# 使用JSON配置文件
python src/main.py --config config.json

# 导入历史排班数据
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --history data/history.csv
```

## 参数说明

| 参数 | 说明 | 默认值 |
|------|------|--------|
| `--nurses-data` | 护士数据 JSON 文件路径 | 必须 |
| `--shifts-data` | 班次数据 JSON 文件路径 | 必须 |
| `--constraints-data` | 约束配置 JSON 文件路径 | 必须 |
| `--max-seconds` | 最大求解时间（秒） | 30 |
| `--export-csv` | 导出周班表 CSV 路径 | 无 |
| `--export-stats-csv` | 导出统计 CSV 路径 | 无 |
| `--history` | 历史排班 CSV 路径 | 无 |
| `--config` | JSON 配置文件路径 | 无 |
| `--verbose` | 显示详细输出 | False |

## 配置文件格式（JSON）

可以使用 JSON 配置文件一次性设置所有参数：

```json
{
  "nurses_data": "data/nurses_sample.json",
  "shifts_data": "data/shifts_sample.json",
  "constraints_data": "data/constraints_sample.json",
  "constraints": {
    "max_night_shifts_per_week": 3,
    "max_consecutive_days": 5,
    "max_seniority_gap": 2,
    "holiday_rotation_years": 2,
    "min_shifts_per_week": 0,
    "max_shifts_per_week": 6,
    "holidays": ["2026-01-01", "2026-02-17"]
  },
  "max_seconds": 30,
  "export_csv": "output/schedule.csv",
  "history": "data/history.csv",
  "verbose": true
}
```

CLI 参数优先级高于配置文件。历史排班 CSV 格式：
```csv
nurse_id,date,shift_type
N001,2025-01-01,0
N002,2025-01-01,3
```

## 输出示例

求解完成后，程序会输出：
1. **求解状态**（OPTIMAL/FEASIBLE/TIMEOUT/INFEASIBLE）
2. **ASCII排班表**：每行一名护士，用emoji表示班次（🌅早/🌇中/🌙夜/⛔休）
3. **班次统计**：总班次数、满足偏好率、夜班分布
4. **约束冲突说明**：解释为什么某些偏好未被满足

## 项目结构

```
nursing-schedule-fairness-solver/
├── data/                    # 样本数据
│   ├── nurses_sample.json
│   ├── shifts_sample.json
│   └── constraints_sample.json
├── src/
│   ├── models/              # 数据模型
│   ├── cp_sat_engine.py      # CP-SAT约束引擎
│   ├── solver.py             # 求解器包装
│   ├── report_generator.py   # 彩色报告生成
│   ├── conflict_explainer.py # 冲突说明生成
│   ├── exporter.py           # CSV导出
│   └── cli.py                # 主CLI入口
├── tests/                   # 单元测试
└── README.md
```

## 约束冲突说明示例

当求解器无法满足所有偏好时，会生成类似这样的说明：

```
【约束冲突说明】
护士 李梅（工号:N004）：
  - 偏好早班，但本周被安排在周三夜班
  - 原因：周三夜班仅3人报名，另有2人因年资更高需优先满足其偏好
护士 王芳（工号:N007）：
  - 偏好中班，但周一至周三均被安排早班
  - 原因：年资权重公平约束要求高年资护士班次数不得低于低年资护士9次以上
```

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |