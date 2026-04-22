---
name: MVP 工程形态与考试绑定（Web-first 版）
description: MVP：Web 应用（就地改造 apps/web）+ 研究生 408 + 冷启动自评+摸底测；桌面与本地课程包移出 MVP
type: project
---

**锚决策：** [web_first_pivot.md](./web_first_pivot.md)（2026-04-22 pivot）

**2026-04-22 决策（替代 2026-04-21 的桌面方案）：**

1. **工程形态：Web 应用**
   - 主形态是浏览器内访问的网页应用，无需下载
   - MVP 前端就地改造现有 `apps/web`（原学习端），不新开 `apps/web-agent`
   - 桌面客户端（Tauri）**不做**；`apps/desktop` scaffold 彻底删除
   - 浏览器插件**延后**，`apps/extension` 暂不进 MVP
   - 移动端不做

2. **考试绑定：研究生考试 408**
   - 数据结构 / 计算机组成原理 / 操作系统 / 计算机网络，四科合卷
   - 四科全做，不走"先做一门验证"
   - 用户具备内容资源支撑同时学习四门
   - 题库、知识点体系、评分细则全部复用 [monorepo_context.md](./monorepo_context.md) 中列出的 408zhentiqiang 已有资产

3. **题库冷启动方案：A + D 组合**
   - **D（用户自评）**：onboarding 时让用户完成四科基础自评
   - **A（摸底测）**：约 8 题诊断测试初始化知识点掌握度（切片 3 实现，见 [kaoyan_agent_slice_plan.md](../implementation/kaoyan_agent_slice_plan.md)）
   - 两个信号结合作为 Agent 个性化推荐的冷启动数据

4. **MVP 数据入口：仅手动补录 + 文件导入**
   - 本地课程包连接器：**不做**（Web 读不到本地文件夹，放弃这条路，参见 [web_first_pivot.md](./web_first_pivot.md) §2）
   - 浏览器插件驱动的 Web 学习连接器（B 站王道等）：**延后**
   - Walking Skeleton 合入 main 后，再启动浏览器插件 track 补学习证据密度
   - MVP 期间学习证据靠"对话 + 学习收据卡"主动汇报生成，数据密度偏低是已知取舍

5. **MVP 时间不限**
   - 用户明确"时间不用考虑在内"，意味着可以做完整版
   - 但 slice 节奏不变（Walking Skeleton 三切片已于 Slice 3 闭环，后续按旅程继续扩 slice），每切片独立验收（见 [kaoyan_agent_slice_plan.md](../implementation/kaoyan_agent_slice_plan.md)）

## 已被本 ADR 推翻的旧决策

| 旧决策（2026-04-21） | 新决策 |
|---------------------|-------|
| 工程形态：桌面应用优先（Electron / Tauri） | Web 应用优先 |
| 数据入口双路并行（本地课程包 + 浏览器插件） | 仅手动补录 + 文件导入；本地课程包删除、浏览器插件延后 |
| "桌面应用能读本地文件，为本地课程包连接器留了可能性" | Web 端不具备，对应场景直接砍 |
| 对话内卡片的"视频播放、文件阅读"两个核心能力 | 视频播放：非核心（无插件时用户在外部浏览器看）；文件阅读：仍是核心（PDF/讲义通过上传导入） |

## How to apply

- 所有 MVP 内容建设、知识点图谱、题库结构围绕 408 四科展开，不做其他考试方向。
- 技术选型优先满足"浏览器内运行 + 对话内卡片 + 文件上传"三件事；任何需要操作系统级能力（读本地文件夹、系统通知、本地播放器）的设计都退回 Web 能力内做。
- onboarding 流程保留"四科基础自评 + 8 题摸底测"两个步骤。
- 任何"本地课程包"、"Tauri"、"desktop shell"、"浏览器插件"相关 PR 在 Walking Skeleton 合入 main 前一律不接收。
- 如果用户后续提到 "22408"，就是 408 考试的简写，不用追问。
