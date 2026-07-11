# AI 陪伴健身教练 · AI Fitness Coach

> 一个懂你节奏的陪伴式健身教练:先接情绪,再缩门槛。它不催你、不用数据训你,只在你想动的时候把门槛降到低得没法拒绝。
> 装了 Garmin 会更懂你的睡眠;装了 TokenStep,还会懂你昨晚陪 AI 熬到几点——**为 AI 重度使用者量身定做**。

---

## 这是什么

市面上的健身 App 大多是打卡器:你没动,它扣你分。这个不一样——它的内核是**陪伴**:

- **先接情绪,再谈任务**。你说累,它第一句先接住,不布置动作。
- **缩门槛是唯一武器**。状态差的日子,任务自动缩到「五分钟拉伸」「楼下走一圈」。保「不断」优先于保「强度」。
- **数据只做引子,不做鞭子**。「昨晚睡得浅,今天轻一点」——不会有「你看你又熬夜」。
- **会自我成长**。每月用你自己的数据跑一次归因,越来越懂什么对你管用。

## 三层数据模型(缺谁都能跑)

| 层 | 需要什么 | 得到什么 |
|---|---|---|
| **Tier 0** | 什么都不用 | 纯陪伴教练:每日开工/收工打卡、报饭、训练日志、月度自省。开箱即用。 |
| **Tier 1** | Garmin 手表 | 简报补上昨夜睡眠 + 白天步数/压力/Body Battery;睡差的天自动只排走路/拉伸。 |
| **Tier 2** | [TokenStep](https://github.com/Backtthefuture/TokenStep) | 把你的 AI 使用**时长 + 强度**纳入归因:它知道你昨晚陪 AI 熬到三点,今天该轻一点。 |

每接一个数据源就更聪明一分;没接的那层对应的内容自动省略,不报错、不编造。

## 快速开始(Tier 0)

```bash
git clone <this-repo> ai-fitness-coach && cd ai-fitness-coach

# 1. 建立你自己的档案(只留本地,已 gitignore)
cp templates/档案.example.md 档案.md
cp templates/教练手记.example.md 教练手记.md

# 2. 生成今日简报
python3 scripts/daily_brief.py
```

如果你用 **Claude Code**,把 `skill/` 装成一个 skill,对它说「教练」即可让它做入职访谈、每日陪伴。

### 手机端(可选)

一个极简聊天页,后端是你本机的 `claude` CLI(需装 Claude Code)。手机连同一 Wi-Fi 即可随时聊、拍饭菜照片:

```bash
cd app && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && cd ..
app/start.sh bg          # 后台常驻,首次启动会打印一个 6 位口令
```

浏览器打开 `http://<你电脑的局域网IP>:8899/`,输口令进门,把它「添加到主屏幕」。

## 进阶:接数据源

**Tier 1/2** 都由配套仓库 [garmin-sleep-attribution](https://github.com/MasaHaruLab/garmin-sleep-attribution) 提供拉数与归因:

```bash
cp scripts/config.example.sh scripts/config.sh
# 编辑 config.sh,设 GARMIN_ATTR_REPO 指向你 clone 的 garmin-sleep-attribution
source scripts/config.sh
python3 scripts/daily_brief.py --pull
```

- **Tier 2** 只要本机装了 [TokenStep](https://github.com/Backtthefuture/TokenStep),归因仓会自动读它的数据,无需额外配置。

## 隐私

**你的一切个人数据都只留在本地。** 档案、教练手记、训练日志、Garmin 数据、饭菜照片——全部在 `.gitignore` 里,永远不进 git、不上传任何服务器。手机端的 AI 回复走的是你自己的 `claude` CLI(你自己的订阅),不经过第三方。

## 许可与致谢

本项目 MIT 许可(见 [LICENSE](LICENSE))。依赖的开源工作见 [CREDITS.md](CREDITS.md)——尤其是 [TokenStep](https://github.com/Backtthefuture/TokenStep)(作者 Chaoqiang Huang,MIT)。

---

# AI Fitness Coach (English)

> A companion fitness coach that meets you where you are: it handles your mood first, then shrinks the task until it's too small to refuse. It never nags or lectures you with data.
> Add a Garmin watch and it understands your sleep; add **TokenStep** and it understands how late you stayed up with your AI last night — **built for heavy AI users**.

## What it is

Most fitness apps are punch-clocks that dock your streak. This one's core is **companionship**: emotion first, then lower the bar. Data is only a gentle prompt, never a whip. It grows: once a month it runs an attribution over *your own* data and gets better at knowing what works for you.

## Three data tiers (each degrades gracefully)

| Tier | Needs | Gives |
|---|---|---|
| **0** | nothing | Pure companion coach: daily check-in, meal logging, training log, monthly review. Works out of the box. |
| **1** | a Garmin watch | Adds last night's sleep + daytime steps/stress/Body Battery; auto-eases training on bad-sleep days. |
| **2** | [TokenStep](https://github.com/Backtthefuture/TokenStep) | Folds your AI-usage **duration + intensity** into the attribution: it knows last night's 3 a.m. AI marathon and goes easy on you today. |

## Quick start (Tier 0)

```bash
git clone <this-repo> ai-fitness-coach && cd ai-fitness-coach
cp templates/档案.example.md 档案.md          # your profile — stays local, gitignored
cp templates/教练手记.example.md 教练手记.md
python3 scripts/daily_brief.py
```

Using **Claude Code**? Install `skill/` as a skill and just say "教练". An optional phone chat app lives in `app/` (backend = your local `claude` CLI).

## Privacy

**All personal data stays local.** Profile, coach notes, training logs, Garmin data, meal photos — all gitignored, never committed, never uploaded. The phone app's replies run through your own `claude` CLI (your own subscription), not any third party.

## License & credits

MIT (see [LICENSE](LICENSE)). Built on the open-source work in [CREDITS.md](CREDITS.md) — notably [TokenStep](https://github.com/Backtthefuture/TokenStep) by Chaoqiang Huang (MIT). The coach converses in Chinese.
