import os
import json
import time
import string
import secrets
import hashlib
import subprocess
import datetime
import sys
import re
from pathlib import Path

from flask import Flask, request, jsonify, make_response, send_file

# Repo root = this file's grandparent. No absolute paths — works wherever cloned.
ROOT = Path(os.environ.get("COACH_ROOT") or Path(__file__).resolve().parent.parent)
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "训练日志"
APP_DIR = ROOT / "app"

# The coach's brain = a locally-installed `claude` CLI (Claude Code). Override
# with COACH_CLI if your binary lives elsewhere or you use a different agent.
COACH_CLI = os.environ.get("COACH_CLI", "claude")

app = Flask(__name__)

def get_passphrase():
    cfg_file = DATA_DIR / "config.json"
    if not cfg_file.exists():
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        pwd = "".join(secrets.choice(string.ascii_lowercase + string.digits) for _ in range(6))
        cfg_file.write_text(json.dumps({"passphrase": pwd}), encoding="utf-8")
        print(f"口令: {pwd}")
        return pwd
    return json.loads(cfg_file.read_text(encoding="utf-8")).get("passphrase", "")

PASSPHRASE_HASH = hashlib.sha256(get_passphrase().encode()).hexdigest()

@app.before_request
def auth_middleware():
    if request.path == "/" or request.path.startswith("/api/login"):
        return
    if request.path.startswith("/api/"):
        cookie_val = request.cookies.get("coach_key")
        if cookie_val != PASSPHRASE_HASH:
            return jsonify({"error": "未登录"}), 401

@app.route("/")
def index():
    return send_file(APP_DIR / "index.html")

@app.route("/api/login", methods=["POST"])
def login():
    pwd = request.json.get("passphrase", "")
    if hashlib.sha256(pwd.encode()).hexdigest() == PASSPHRASE_HASH:
        resp = make_response(jsonify({"ok": True}))
        resp.set_cookie("coach_key", PASSPHRASE_HASH, httponly=True, samesite="Lax", max_age=180*24*3600)
        return resp
    return jsonify({"error": "口令错误"}), 403

def get_today_str():
    return datetime.date.today().strftime("%Y-%m-%d")

def get_month_str():
    return datetime.date.today().strftime("%Y-%m")

def read_file(path, default=""):
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default

def get_brief():
    today = get_today_str()
    brief_file = DATA_DIR / "briefs" / f"{today}.txt"
    if not brief_file.exists():
        subprocess.run([sys.executable, str(ROOT / "scripts" / "daily_brief.py")], timeout=60)
    return read_file(brief_file, "简报还没生成")

def get_today_log():
    content = read_file(LOG_DIR / f"{get_month_str()}.md")
    today = get_today_str()
    if not content:
        return ""
    res = []
    in_today = False
    for line in content.splitlines():
        if line.startswith("## "):
            if in_today:
                break
            if today in line:
                in_today = True
                res.append(line)
        elif in_today:
            res.append(line)
    return "\n".join(res)

def get_history(limit=20):
    today = get_today_str()
    chat_file = DATA_DIR / "chat" / f"{today}.jsonl"
    if not chat_file.exists():
        return []
    lines = chat_file.read_text(encoding="utf-8").strip().splitlines()
    return [json.loads(line) for line in lines[-limit:] if line]

def append_chat(role, text):
    today = get_today_str()
    chat_dir = DATA_DIR / "chat"
    chat_dir.mkdir(parents=True, exist_ok=True)
    chat_file = chat_dir / f"{today}.jsonl"
    entry = {"role": role, "text": text, "ts": int(time.time())}
    with open(chat_file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

def merge_log(extracted_fields):
    if not extracted_fields:
        return
    today_dt = datetime.date.today()
    month_str = today_dt.strftime("%Y-%m")
    today_str = today_dt.strftime("%Y-%m-%d")
    weekday_char = "一二三四五六日"[today_dt.weekday()]

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOG_DIR / f"{month_str}.md"

    content = read_file(log_file)
    if not content:
        content = f"# 训练日志 · {month_str}\n\n"

    lines = content.splitlines()
    start_idx, end_idx = -1, -1

    for i, line in enumerate(lines):
        if line.startswith("## ") and today_str in line:
            start_idx = i
            break

    if start_idx != -1:
        for i in range(start_idx + 1, len(lines)):
            if lines[i].startswith("## "):
                end_idx = i
                break
        if end_idx == -1:
            end_idx = len(lines)

        today_lines = lines[start_idx:end_idx]

        for i, line in enumerate(today_lines):
            match = re.match(r"^- ([^:]+): (.*)$", line)
            if match:
                k = match.group(1).strip()
                if k in extracted_fields:
                    today_lines[i] = f"{line}; {extracted_fields[k]}"
                    del extracted_fields[k]

        if extracted_fields:
            last_field_idx = 0
            for i, line in enumerate(today_lines):
                if line.startswith("- "):
                    last_field_idx = i
            insert_idx = last_field_idx + 1 if last_field_idx > 0 else 1
            for k, v in extracted_fields.items():
                today_lines.insert(insert_idx, f"- {k}: {v}")
                insert_idx += 1

        lines = lines[:start_idx] + today_lines + lines[end_idx:]
    else:
        if lines and lines[-1].strip():
            lines.append("")
        lines.append(f"## {today_str} (周{weekday_char})")
        for k, v in extracted_fields.items():
            lines.append(f"- {k}: {v}")

    new_content = "\n".join(lines) + "\n"
    tmp_file = log_file.with_suffix(".tmp")
    tmp_file.write_text(new_content, encoding="utf-8")
    os.replace(tmp_file, log_file)

def run_coach_turn(user_message, photo_note=""):
    append_chat("user", user_message)
    try:
        template = read_file(APP_DIR / "coach_prompt.txt")
        prompt = template
        for k, v in [
            ("{profile}", read_file(ROOT / "档案.md")),
            ("{journal}", read_file(ROOT / "教练手记.md")),
            ("{brief}", get_brief()),
            ("{today_log}", get_today_log() or "(今天还没记录)"),
            ("{history}", "\n".join(f"{'用户' if h['role']=='user' else '教练'}: {h['text']}" for h in get_history(10))),
            ("{photo_note}", photo_note),
            ("{user_message}", user_message)
        ]:
            prompt = prompt.replace(k, v)

        res = subprocess.run(
            [COACH_CLI, "-p", prompt, "--allowedTools", "Read"],
            cwd=ROOT, capture_output=True, text=True, timeout=150
        )
        if res.returncode != 0 or not res.stdout.strip():
            raise Exception("coach CLI failed or empty output")

        reply = res.stdout.strip()
        extracted = {}
        log_pattern = re.compile(r"```log\n(.*?)\n```", re.DOTALL)
        match = log_pattern.search(reply)
        if match:
            for line in match.group(1).splitlines():
                if ":" in line:
                    k, v = [x.strip() for x in line.split(":", 1)]
                    if k in ["运动", "饮食", "感觉", "明日约定"]:
                        extracted[k] = v
            reply = log_pattern.sub("", reply).strip()
            merge_log(extracted)
    except Exception as e:
        with open(DATA_DIR / "app.log", "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now()} Error: {str(e)}\n")
        reply = "教练走神了,再说一遍?🙈"

    append_chat("coach", reply)
    return reply

@app.route("/api/state", methods=["GET"])
def state():
    return jsonify({
        "brief": get_brief(),
        "today_log": get_today_log(),
        "history": get_history(20)
    })

@app.route("/api/message", methods=["POST"])
def message():
    return jsonify({"reply": run_coach_turn(request.json.get("text", ""))})

@app.route("/api/photo", methods=["POST"])
def photo():
    file = request.files.get("photo")
    if not file:
        return jsonify({"error": "缺少照片"}), 400

    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    meals_dir = DATA_DIR / "meals"
    meals_dir.mkdir(parents=True, exist_ok=True)
    path = meals_dir / f"{ts}.jpg"
    file.save(path)

    msg = request.form.get("text", "") or "(发来一张照片)"
    note = f"# 用户发来一张照片(大概率是饭菜)\n照片文件: {path.absolute()}\n你有 Read 工具,先读这张图再回应。"
    return jsonify({"reply": run_coach_turn(msg, note)})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("COACH_PORT", 8899)))
