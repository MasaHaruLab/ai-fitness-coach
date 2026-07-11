#!/usr/bin/env python3
"""闭环仪器自检:简报 / Garmin 新鲜度 / 当日日志 / 手机端 是否健康。

Garmin 检查只在配置了 GARMIN_ATTR_REPO(Tier 1)时才跑,否则跳过。
"""
import os
import sys
import datetime
import argparse
import csv
import urllib.request
import urllib.error
import socket

def get_default_coach_root():
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def get_attr_data_root():
    root = os.environ.get('ATTR_DATA_ROOT')
    if root:
        return root
    repo = os.environ.get('GARMIN_ATTR_REPO')
    return os.path.join(os.path.expanduser(repo), 'data') if repo else None

def main():
    parser = argparse.ArgumentParser(description="闭环仪器自检")
    parser.add_argument('--date', type=str, default=None, help='日期 YYYY-MM-DD (默认今日)')
    args = parser.parse_args()

    if args.date:
        try:
            target_date = datetime.datetime.strptime(args.date, "%Y-%m-%d").date()
        except ValueError:
            print("🔴 日期格式错误，请使用 YYYY-MM-DD")
            sys.exit(1)
    else:
        target_date = datetime.date.today()

    date_str = target_date.strftime("%Y-%m-%d")
    year_month = target_date.strftime("%Y-%m")

    coach_root = os.environ.get('COACH_ROOT', get_default_coach_root())
    attr_data_root = get_attr_data_root()

    has_error = False

    # Check 1: 今日简报
    brief_path = os.path.join(coach_root, 'data', 'briefs', f'{date_str}.txt')
    if os.path.exists(brief_path) and os.path.getsize(brief_path) > 0:
        print("✅ 今日简报")
    else:
        print("🔴 今日简报: 文件不存在或为空")
        has_error = True

    # Check 2: Garmin新鲜度 (Tier 1 only)
    if not attr_data_root:
        print("⏭️ Garmin新鲜度: 未配置 GARMIN_ATTR_REPO,跳过 (Tier 0)")
    else:
        garmin_path = os.path.join(attr_data_root, 'garmin_sleep.csv')
        if not os.path.exists(garmin_path):
            print("🔴 Garmin新鲜度: 文件缺失")
            has_error = True
        else:
            try:
                latest_night = None
                with open(garmin_path, 'r', encoding='utf-8') as f:
                    for row in csv.reader(f):
                        if not row:
                            continue
                        try:
                            d = datetime.datetime.strptime(row[0], "%Y-%m-%d").date()
                            if latest_night is None or d > latest_night:
                                latest_night = d
                        except ValueError:
                            continue
                if latest_night is None:
                    print("🔴 Garmin新鲜度: 无有效数据")
                    has_error = True
                else:
                    delta = (target_date - latest_night).days
                    if delta > 2:
                        print(f"🔴 Garmin新鲜度: 止于{latest_night},落后{delta}天")
                        has_error = True
                    else:
                        print("✅ Garmin新鲜度")
            except Exception as e:
                print(f"🔴 Garmin新鲜度: 读取失败 ({e})")
                has_error = True

    # Check 3: 当日日志
    log_path = os.path.join(coach_root, '训练日志', f'{year_month}.md')
    if os.path.exists(log_path):
        with open(log_path, 'r', encoding='utf-8') as f:
            content = f.read()
            if f"## {date_str}" in content:
                print("✅ 当日日志")
            else:
                print("🔴 当日日志: 未找到当日记录")
                has_error = True
    else:
        print("🔴 当日日志: 文件不存在")
        has_error = True

    # Check 4: 手机端
    app_server_path = os.path.join(coach_root, 'app', 'server.py')
    if not os.path.exists(app_server_path):
        print("⏭️ 手机端: 未建,跳过")
    else:
        port = os.environ.get('COACH_PORT', '8899')
        url = f"http://127.0.0.1:{port}/api/state"
        try:
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=2):
                pass
            print("✅ 手机端")
        except urllib.error.HTTPError:
            print("✅ 手机端")
        except (urllib.error.URLError, socket.timeout, ConnectionRefusedError, OSError):
            print("🔴 手机端: 连接失败")
            has_error = True

    sys.exit(1 if has_error else 0)

if __name__ == "__main__":
    main()
