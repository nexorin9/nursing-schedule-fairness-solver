# Nursing Schedule CP-SAT Fairness Solver

Models nursing scheduling constraints (seniority权重权重、个人申请、夜班上限、连续上班限制) as a CP-SAT problem, outputs schedule plans accepted by multiple parties in seconds, and generates constraint conflict explanations showing "who got which unwanted shift and why" — CLI tool for head nurses to use directly.

## Tech Stack

- Python (OR-Tools CP-SAT)
- Rich (colored output)

## Features

- **CP-SAT Constraint Solving**: Uses Google OR-Tools CP-SAT solver for complex scheduling constraints
- **Multi-dimensional Constraint Modeling**:
  - Seniority weight fairness constraints (prevents senior nurses from being disadvantaged)
  - Personal shift preferences (soft constraint,尽量满足)
  - Night shift upper limit control
  - Consecutive workday limits
  - Holiday rotation fairness (same nurse cannot work the same holiday for N consecutive years)
  - Multi-team collaborative scheduling mode
- **Constraint Conflict Explanations**: Auto-generates Chinese explanations of "who got which unwanted shift and why"
- **Colorful CLI Reports**: Beautiful and readable schedules using Rich library
- **CSV Export**: Export weekly schedules for printing
- **Historical Schedule Data Import**: Import historical records for holiday rotation constraints
- **Sensitivity Analysis**: Analyze impact of constraint relaxation on solve time and solution quality
- **JSON Configuration File Support**: Configure all parameters via JSON

## Installation

```bash
pip install -r requirements.txt
```

## Usage

```bash
# Run with sample data
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json

# Export CSV
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --export-csv output/schedule.csv

# Custom solve timeout
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --max-seconds 60

# Use JSON config file
python src/main.py --config config.json

# Import historical schedule data
python src/main.py \
  --nurses-data data/nurses_sample.json \
  --shifts-data data/shifts_sample.json \
  --constraints-data data/constraints_sample.json \
  --history data/history.csv
```

## Parameter Reference

| Parameter | Description | Default |
|-----------|-------------|---------|
| `--nurses-data` | Nurse data JSON file path | Required |
| `--shifts-data` | Shift data JSON file path | Required |
| `--constraints-data` | Constraints config JSON file path | Required |
| `--max-seconds` | Max solve time (seconds) | 30 |
| `--export-csv` | Weekly schedule CSV export path | None |
| `--export-stats-csv` | Statistics CSV export path | None |
| `--history` | Historical schedule CSV path | None |
| `--config` | JSON config file path | None |
| `--verbose` | Show verbose output | False |

## Configuration File Format (JSON)

All parameters can be set via JSON config file:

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

CLI parameters take precedence over config file. Historical schedule CSV format:
```csv
nurse_id,date,shift_type
N001,2025-01-01,0
N002,2025-01-01,3
```

## Output Example

After solving, the program outputs:
1. **Solve Status** (OPTIMAL/FEASIBLE/TIMEOUT/INFEASIBLE)
2. **ASCII Schedule Table**: One nurse per row, emoji for shifts (🌅 early/🌇 mid/🌙 night/⛔ off)
3. **Shift Statistics**: Total shifts, preference satisfaction rate, night shift distribution
4. **Constraint Conflict Explanations**: Why certain preferences were not satisfied

## Project Structure

```
nursing-schedule-fairness-solver/
├── data/                    # Sample data
│   ├── nurses_sample.json
│   ├── shifts_sample.json
│   └── constraints_sample.json
├── src/
│   ├── models/              # Data models
│   ├── cp_sat_engine.py      # CP-SAT constraint engine
│   ├── solver.py             # Solver wrapper
│   ├── report_generator.py   # Colorful report generator
│   ├── conflict_explainer.py # Conflict explanation generator
│   ├── exporter.py           # CSV export
│   └── cli.py                # Main CLI entry
├── tests/                   # Unit tests
└── README.md
```

## Constraint Conflict Explanation Example

When the solver cannot satisfy all preferences, it generates explanations like:

```
【Constraint Conflict Explanation】
Nurse Li Mei (ID:N004):
  - Prefers early shift, but assigned to Wednesday night shift this week
  - Reason: Only 3 people signed up for Wednesday night shift, and 2 others have higher seniority and their preferences take priority
Nurse Wang Fang (ID:N007):
  - Prefers mid shift, but assigned early shifts from Monday to Wednesday
  - Reason: Seniority weight fairness constraint requires high-seniority nurses to have no more than 9 fewer shifts than low-seniority nurses
```

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
