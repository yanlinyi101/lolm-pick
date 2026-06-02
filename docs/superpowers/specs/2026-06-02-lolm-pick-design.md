---
owner: yanlinyi
version: 0.2
status: draft
last_updated: 2026-06-02
---

# LOLM Pick Advisor — Design Spec

> 若代码与本 spec 不一致，以本 spec 为准；PR 合并前需同步更新本文档。

## 0. Problem

LOLM 排位选人阶段约 30-60 秒，玩家需要快速决定克制对手的英雄。目前没有专为选人阶段设计的工具——查攻略网站慢且需要离开游戏，凭记忆选人在版本更新后容易失效。

本 app 的目标：在选人结束前（<10s）给出基于当前版本数据的克制建议，且操作步骤不超过"双击 + 说话"两步。

## Overview

iOS app for ranked LOLM players. During champion select, user wakes the app via a hardware shortcut, speaks enemy champion names by voice, and receives counter-pick recommendations within ~5 seconds. Results also arrive as a push notification so the user can switch back to the game immediately.

Phase A (v1): Counter-pick recommendations based on win-rate data.
Phase B (v2): Add AI-generated explanation of *why* a pick is recommended.

---

## 1. Target User & Core Flow

**User:** Ranked LOLM player mid-champion-select on iPhone.

**Flow:**
1. Enemy bans/picks appear on screen
2. User double-taps iPhone back (Back Tap shortcut) → app opens in voice-ready state
3. User speaks enemy champion names (e.g. "盲僧 艾希 赵信")
4. App confirms recognition on-screen, sends request to backend
5. User switches back to game
6. Within ~5s, push notification arrives with top 3 counter-pick recommendations
7. User taps notification or opens app for full ranked list

---

## 2. Data Sources

| Data | Source | Method | Auth | Update Cadence |
|------|--------|---------|------|----------------|
| Hero list (138 heroes, names, roles, images) | `game.gtimg.cn/images/lgamem/act/lrlib/js/heroList/hero_list.js` | Direct JSON | None | Weekly sync |
| Win rate / pick rate / ban rate (by tier × position) | `mlol.qt.qq.com/go/lgame_battle_info/hero_rank_list_v2` | Direct JSON | None | Daily sync |
| Per-hero stats | `mlol.qt.qq.com/go/lgame_battle_info/hero_rank_data_v2?hero_id={id}` | Direct JSON | None | Daily sync |
| Counter matchup win rates | `wildriftcounter.com/champions/{name}/` | HTML scrape | None | Weekly sync |
| Build / rune recommendations | — | Deferred (requires auth) | — | v2 |

**Tier mapping:** 1=钻石+, 2=大师+, 3=王者, 4=峡谷之巅
**Position mapping:** 1=中路, 2=上单, 3=下路, 4=辅助, 5=打野

---

## 3. Architecture

```
┌──────────────────────────────────────────┐
│  Scraper (Python, APScheduler)           │
│  - Daily: mlol.qt.qq.com rank APIs       │
│  - Weekly: wildriftcounter.com HTML      │
│  → writes to PostgreSQL                  │
└────────────────┬─────────────────────────┘
                 │
┌────────────────▼─────────────────────────┐
│  Backend (Python FastAPI)                │
│  PostgreSQL + Redis (24h TTL cache)      │
│                                          │
│  POST /picks/recommend                   │
│    body: { enemy_heroes: [...], role? }  │
│    → returns ranked counter list         │
│    → triggers APNs push on completion    │
│                                          │
│  GET /heroes                             │
│    → full hero list with aliases         │
└────────────────┬─────────────────────────┘
                 │ HTTPS REST
┌────────────────▼─────────────────────────┐
│  Flutter iOS App                         │
│  - Wake: Back Tap → iOS Shortcut → app  │
│  - Voice: iOS SpeechRecognizer (on-device│
│  - Name parse: fuzzy match vs hero list  │
│  - Push: APNs (result arrives in ~5s)   │
└──────────────────────────────────────────┘
```

---

## 4. 数据模型（能力描述）

系统需持久化以下三类数据（具体表结构 / 存储引擎在实现计划中定义）：

- **英雄主数据**：唯一标识、中文名、称号、拼音别名、角色、路线、头像 URL、第三方克制站英文 slug。
- **每日胜率统计**：按（英雄 × 位置 × 段位）维度存储胜率 / 登场率 / BAN 率，保留历史快照以支持趋势分析。
- **克制对位数据**：每对（英雄A, 英雄B）存储"英雄A 克制 英雄B"的胜率与样本量，附最近更新时间。

**关键约束：** 英雄主数据中的拼音别名（如 "gailun"）与第三方克制站的英文 slug（如 "garen"）不同，需维护一份 138 条的静态映射文件（一次性手工建立，后续随新英雄增量更新）。

---

## 5. Recommendation Logic (Phase A)

**输入：** 敌方英雄 ID 列表（1-5 个）+ 可选的玩家位置。

**能力描述：**
- 对每个候选英雄（若指定位置则按位置过滤），综合两个维度计算推荐分数：
  - **克制强度（主要权重）**：该英雄对当前敌方阵容的对位胜率，按样本量加权汇总。
  - **总体强度（次要权重）**：该英雄在当前版本、玩家段位（默认钻石+）的整体胜率。
- 返回综合分数最高的前 10 名英雄。

具体权重比例在实现计划中定义且可配置。

**降级规则：** 若某对位缺少克制数据，则该英雄仅按总体强度计分，并在结果中标注"无对位数据"。

---

## 6. iOS Wake Mechanism

**Primary:** Back Tap (iPhone 8+)
- Settings → Accessibility → Touch → Back Tap → Double Tap → "Open LOLM Pick"
- The Shortcut opens the app with URL scheme `lolmpick://voice`
- App handles `lolmpick://voice` on launch/foreground → immediately activates voice input

**Alternative (iPhone 15 Pro+):** Action Button configured to same Shortcut

**Voice input:**
- 语音识别需在本地（on-device）执行，不依赖网络，识别延迟 ≤ 2s
- Listens for champion names using fuzzy match against hero list (name + alias)
- Shows recognized names as chips in real-time for user to confirm
- User can tap chips to remove incorrect recognitions
- Confirm button (or 3s silence) sends the request

---

## 7. Push Notification (APNs)

- Backend sends APNs notification when recommendation is computed (~1-3s after request)
- Notification body: "推荐：[英雄A] [英雄B] [英雄C] 克制当前对手阵容"
- Tapping notification opens app to full result screen
- Full result shows: ranked hero list, counter score, win rate, champion image

---

## 8. Metrics & Constraints

**延迟预算：**

| Step | Target |
|------|--------|
| Voice recognition (on-device) | ≤3s |
| Champion name fuzzy match | <100ms |
| Backend counter lookup (cache hit) | <500ms |
| APNs delivery | 1-2s |
| **Total to notification** | **~5s** |

**数据更新约束：**
- 胜率数据每日同步一次，结果中标注数据日期。
- 克制对位数据每周同步一次。
- 英雄主数据每周同步一次（捕获新英雄）。

---

## 9. Tech Stack

| Layer | Choice | Rationale |
|-------|--------|-----------|
| iOS app | Flutter | iOS-first, Android-ready later |
| Backend | Python FastAPI | Fast to build, async support |
| Database | PostgreSQL | Relational, good for analytics later |
| Cache | Redis | Sub-millisecond lookups for hot data |
| Hosting | Single VPS (e.g. 腾讯云/阿里云) | Low cost for v1 |
| Push | APNs via `httpx` + p8 key | Native iOS push |

---

## 10. Acceptance Criteria

- [ ] 从 Back Tap 到语音 UI 激活 ≤ 1.5s（10 次平均）
- [ ] 说出已有英雄中文名，识别准确率 ≥ 90%（测试集：20 个英雄名各说 3 遍）
- [ ] 输入 1-5 个敌方英雄后，推送通知到达 ≤ 8s（P95，Wi-Fi 环境）
- [ ] 推荐列表中，至少 1 个英雄在 wildriftcounter.com 对应对手的克制榜前 5 名
- [ ] 后端胜率数据每日更新后，与 mlol.qt.qq.com 官网误差 ≤ 0.5%
- [ ] 在结果页能看到每个推荐英雄的：克制分数、版本胜率、头像

## 11. Error Handling 边界

- **后端无响应 / 超时（>10s）：** app 显示错误提示，用户可手动重试；不发推送。
- **推送通知未到达：** 用户切回 app 可直接看到结果（结果同时显示在 app 内，不只依赖推送）。
- **语音识别 0 个有效英雄名：** 不发起请求，提示"未识别到英雄，请重试"。
- **数据源更新失败（如 wildriftcounter.com 不可访问）：** 保留上次成功数据，在结果页标注"克制数据更新于 X 天前"。
- **空输入 / 超量输入：** 敌方英雄数量限定 1-5，超出部分忽略并提示。

## 12. Out of Scope (v1)

- Ban phase recommendations
- Build / rune recommendations (deferred, requires auth scraping)
- Team synergy analysis
- Android version
- AI-generated explanations (Phase B)
- User accounts / match history tracking
