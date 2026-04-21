---
name: kaoyanAgent MVP 数据模型整合决策
description: Schema 隔离、主键策略、题目引用、用户表扩展、多态引用等 9 项核心决策
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 核心决策（M1–M8 + U1）

| # | 项 | 决定 |
|---|---|------|
| M1 | Schema 隔离 | `public` 保留 `users` / `questions`（apps/api 原位）；新表全放 `kaoyan_agent` schema |
| M2 | 主键类型 | **混合**：内部聚合根（session/thread/activity）用 UUID v7；`user_id` FK 必须 BIGINT（对应 `public.users.id`）；题目引用用 `question_uid` TEXT |
| M3 | 时间戳 | `TIMESTAMPTZ` 全局；"4AM 日界点"在应用层按用户 locale 计算 |
| M4 | 多态引用 | `ref_type` + `ref_id TEXT` 多态；应用层校验；`(ref_type, ref_id)` 联合索引 |
| M5 | 题目引用 | 统一用 `question_uid`（TEXT 64，UNIQUE on `questions.question_uid`）；不冗余 db_id |
| M6 | pointId 存储 | `point_ids TEXT[]`；应用层对照 `config/question-bank/syllabus.json` 校验；不建表 |
| M7 | JSON 字段 | `JSONB` 全局；结构化字段才单列 |
| M8 | 软删除 | 用户数据/学习记录软删（`deleted_at` 或 `removed_at`）；事件类硬删 |
| U1 | `users` 扩展 | 直接在 `public.users` 加 3 列：`email VARCHAR(255) NULL` / `auth_mode VARCHAR(16)` / `local_uuid VARCHAR(36) NULL`；由 apps/api Alembic 管理迁移 |

## 与 apps/api 共享资源

| 资源 | 位置 | 共享方式 |
|------|------|---------|
| `users` 表 | `public.users` | BIGINT `id` FK；kaoyanAgent 仅读不改业务字段 |
| `questions` 表 | `public.questions` | 通过 `question_uid` JOIN；kaoyanAgent 只读 |
| JWT 签名密钥 | 环境变量 `secret_key` | 两个服务共享；HS256 |
| 数据库实例 | 同一 PostgreSQL | 不同 schema |

## JWT 集成规范

| 项 | 决定 |
|---|------|
| 算法 | HS256 |
| 密钥 | 共享 `secret_key` 环境变量 |
| Access token 验证 | apps/agent 独立验证 |
| Refresh token | apps/agent **不做**；走 `apps/api` 的 `/api/v1/auth/refresh` |
| Claims | 兼容 apps/api：`sub`（account）/ `type` / `iat` / `exp` / `jti` |

## apps/api 调研关键事实

| 事实 | 值 |
|------|-----|
| `users.id` 类型 | BIGINT 自增（不是 UUID）|
| `users` 登录字段 | `account`（username），**无 email** |
| `questions` 主键 | `id` INT + `question_uid` TEXT UNIQUE + 自然键 `(exam_code, year, question_id)` |
| 题目存储 | DB 存储；`content/questions/*.md` 仅作**草稿编辑**源，非运行时源 |
| `user_sessions` 表 | **不存在**；JWT 完全无状态 |
| JWT refresh fingerprint | `fp` = HMAC(password_hash)；跨服务 refresh 不可行 |

## 表总览

- 10 个域，34 张新表
- `public.users` 追加 3 列
- `public.user_sessions` **不复用**（原本不存在）

**How to apply:**
- 写 Alembic migration 时，kaoyan_agent schema 的表在独立 Alembic 实例管理；`public.users` 加列走 apps/api Alembic。
- 任何新表 `user_id` 字段类型 = `BIGINT`，FK 指向 `public.users(id)`。
- 任何题目引用字段统一命名 `question_uid`，类型 `VARCHAR(64)` 或 `TEXT`。
- 多态引用字段命名规范：`ref_type VARCHAR(32)` + `ref_id TEXT` + `(ref_type, ref_id)` 联合索引。
- UUID v7 生成由应用层负责（Python `uuid6` 或 `uuid_utils` 库）。
