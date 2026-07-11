#!/usr/bin/env python3
"""教练每日简报生成器。

数据分层,缺谁都能跑:
  Tier 0（无硬件）：训练日志 + 打卡状态。
  Tier 1（Garmin 手表）：设 GARMIN_ATTR_REPO 指向 garmin-sleep-attribution 仓，
                         简报补上昨夜睡眠 + 白天指标。
  Tier 2（TokenStep）：同一个归因仓从本机 TokenStep 数据算出 AI 强度/时长，
                       简报补上「AI强度」行。
缺的数据源对应的行自动省略，不报错、不编造。
"""
import csv
import datetime
import pathlib
import argparse
import subprocess
import os
import sys

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--date', help='Target date (YYYY-MM-DD)', default=datetime.date.today().isoformat())
    parser.add_argument('--pull', action='store_true', help='Pull latest Garmin data (needs GARMIN_ATTR_REPO)')
    args = parser.parse_args()

    # Validate date format
    try:
        target_date = datetime.datetime.strptime(args.date, '%Y-%m-%d').date()
    except ValueError:
        print('Error: Invalid date format. Use YYYY-MM-DD.', file=sys.stderr)
        sys.exit(2)

    # Optional Garmin/TokenStep attribution repo (Tier 1/2). Unset -> Tier 0.
    attr_repo_env = os.environ.get('GARMIN_ATTR_REPO')
    attr_repo = pathlib.Path(attr_repo_env).expanduser() if attr_repo_env else None

    # Handle pull request
    pull_success = True
    if args.pull:
        if attr_repo and (attr_repo / '.garmin_tokens').exists():
            venv_py = attr_repo / '.venv' / 'bin' / 'python'
            puller = str(venv_py) if venv_py.exists() else sys.executable
            try:
                subprocess.run([puller, str(attr_repo / 'scripts' / 'pull_garmin.py'), '7'],
                               check=True, capture_output=True)
            except subprocess.CalledProcessError:
                pull_success = False
            # refresh presence-gated AI usage too; stale CSV is better than no brief
            try:
                subprocess.run([puller, str(attr_repo / 'scripts' / 'extract_ai_usage.py')],
                               check=True, capture_output=True, timeout=600)
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                pass
        else:
            pull_success = False

    # Define paths (env overrides let tests inject fixture trees)
    coach_repo = pathlib.Path(os.environ.get('COACH_DATA_ROOT') or pathlib.Path(__file__).parent.parent)
    attr_data = pathlib.Path(os.environ.get('ATTR_DATA_ROOT')) if os.environ.get('ATTR_DATA_ROOT') \
        else (attr_repo / 'data' if attr_repo else None)
    sleep_csv = (attr_data / 'garmin_sleep.csv') if attr_data else None
    ai_csv = (attr_data / 'ai_usage.csv') if attr_data else None
    daily_csv = (attr_data / 'garmin_daily.csv') if attr_data else None
    training_log_dir = coach_repo / '训练日志'
    output_dir = coach_repo / 'data' / 'briefs'
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f'{args.date}.txt'

    # Read data functions
    def read_csv_latest(csv_path, date_col, target_date):
        if not csv_path or not csv_path.exists():
            return None
        latest_date = None
        latest_row = None
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            for row in reader:
                row_date = datetime.datetime.strptime(row[date_col], '%Y-%m-%d').date()
                if row_date <= target_date:
                    if latest_date is None or row_date > latest_date:
                        latest_date = row_date
                        latest_row = row
        return latest_row

    # Read sleep data
    sleep_data = read_csv_latest(sleep_csv, 'night', target_date)
    sleep_stale = False
    if sleep_data and sleep_data['night'] != target_date.isoformat():
        sleep_date = datetime.datetime.strptime(sleep_data['night'], '%Y-%m-%d').date()
        if (target_date - sleep_date).days > 1:
            sleep_stale = True

    # Read AI usage data
    ai_data = read_csv_latest(ai_csv, 'date', target_date)
    ai_stale = False
    if ai_data and ai_data['date'] != target_date.isoformat():
        ai_date = datetime.datetime.strptime(ai_data['date'], '%Y-%m-%d').date()
        if (target_date - ai_date).days > 1:
            ai_stale = True

    # Read daily data
    daily_data = read_csv_latest(daily_csv, 'date', target_date)
    daily_stale = False
    if daily_data and daily_data['date'] != target_date.isoformat():
        daily_date = datetime.datetime.strptime(daily_data['date'], '%Y-%m-%d').date()
        if (target_date - daily_date).days > 1:
            daily_stale = True

    # Read training log
    log_file = training_log_dir / f'{target_date.strftime("%Y-%m")}.md'
    yesterday = target_date - datetime.timedelta(days=1)
    yesterday_str = yesterday.strftime('%Y-%m-%d')
    log_entry_exists = False
    tomorrow_plan = None

    if log_file.exists():
        with open(log_file, 'r', encoding='utf-8') as f:
            content = f.read()
            if f'## {yesterday_str}' in content:
                log_entry_exists = True
            # 明日约定: take it from the most recent entry <= yesterday
            # (entries are appended chronologically, so the last match wins)
            in_eligible_entry = False
            for line in content.split('\n'):
                if line.startswith('## '):
                    in_eligible_entry = line[3:13] <= yesterday_str
                elif in_eligible_entry and line.strip().startswith('- 明日约定:'):
                    tomorrow_plan = line.split(':', 1)[1].strip()

    # Format output
    weekday_map = '一二三四五六日'
    weekday = weekday_map[target_date.weekday()]

    # Sleep section (Tier 1 — omitted entirely when no attribution repo)
    sleep_lines = []
    if sleep_data:
        sleep_lines.append(f"昨夜: 睡{sleep_data['total_sleep_h']}h 评分{sleep_data['sleep_score']} | "
                          f"{sleep_data['bedtime']}上床 {sleep_data['waketime']}起 | "
                          f"HRV {sleep_data['hrv_last_night']} 静息HR {sleep_data['resting_hr']}")
    elif attr_data:
        sleep_lines.append("昨夜: 无数据")

    # AI section (Tier 1/2)
    ai_lines = []
    if ai_data:
        last_ai_decimal = float(ai_data['last_ai_decimal'])
        last_ai_local = ai_data['last_ai_local']
        if last_ai_decimal >= 24:
            ai_lines.append(f"AI: 昨晚最后一次用到 {last_ai_local}(过了午夜)")
        elif last_ai_decimal >= 22:
            ai_lines.append(f"AI: 昨晚最后一次用到 {last_ai_local}(偏晚)")
        else:
            ai_lines.append(f"AI: 昨晚最后一次用到 {last_ai_local}")

    # AI intensity from the presence-gated ai_usage.csv (Tier 2 — TokenStep):
    # only tokens/hours while the user was actually at the desk. Line omitted when absent.
    if ai_csv:
        try:
            with open(ai_csv, encoding='utf-8') as f:
                for row in csv.DictReader(f):
                    if row.get('date') != yesterday_str:
                        continue
                    if row.get('tokens_day'):
                        ai_lines.append(
                            f"AI强度: 昨天在场 {int(row['tokens_day']) / 1e8:.1f}亿 tokens"
                            f" · 活跃{row.get('ai_hours_day') or 0}小时"
                            f" | 晚8点后 {int(row.get('tokens_evening') or 0) / 1e8:.1f}亿")
                    break
        except OSError:
            pass

    # Daily section (Tier 1)
    daily_lines = []
    if daily_data:
        daily_lines.append(f"今日: 步数{daily_data['steps']} | "
                          f"Body Battery {daily_data['body_battery_high']}/{daily_data['body_battery_low']} | "
                          f"压力均值{daily_data['stress_avg']}")

    # Log section (Tier 0 — always present)
    log_lines = []
    log_status = "昨天已记录 ✅" if log_entry_exists else "昨天没记 ⏸"
    log_lines.append(f"打卡: {log_status}")
    if tomorrow_plan:
        log_lines.append(f"明日约定: {tomorrow_plan}")
    else:
        log_lines.append("明日约定: 还没约(今天开工时定一个)")

    # Footer
    footer_lines = []
    if args.pull and not pull_success:
        footer_lines.append("未登录/未配置归因仓,跳过拉数")
    stale_data = []
    if sleep_stale:
        stale_data.append(f"睡眠数据止于 {sleep_data['night']}")
    if ai_stale:
        stale_data.append(f"AI数据止于 {ai_data['date']}")
    if daily_stale:
        stale_data.append(f"日间数据止于 {daily_data['date']}")
    if stale_data:
        footer_lines.append("⚠️ " + "，".join(stale_data) + "，不新鲜(登录后跑 --pull 可更新)")

    # Combine all sections
    output = [
        f"📋 教练简报 {args.date} ({weekday})",
        *sleep_lines,
        *ai_lines,
        *daily_lines,
        *log_lines,
        *footer_lines
    ]

    # Print and write
    print('\n'.join(output))
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write('\n'.join(output))

if __name__ == '__main__':
    main()
