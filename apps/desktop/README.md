# kaoyan-agent-desktop

kaoyanAgent 桌面端（Tauri + Vue 3.5）。

## 前置

- Node.js 20+
- Rust stable（`rustup default stable`）
- Tauri 2 前置：https://tauri.app/start/prerequisites/

## 开发

```bash
npm install
npm run tauri:dev         # 启 Tauri 外壳 + Vite 开发服务器
# 或
npm run dev               # 仅启 Vue 开发服务器（浏览器调试用）
```

## 目录

```
apps/desktop/
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json
├── src/
│   ├── main.ts          # Vue 入口
│   ├── App.vue
│   ├── router/          # vue-router
│   ├── stores/          # pinia
│   ├── services/
│   │   ├── sse.ts       # SSE client
│   │   ├── actions.ts   # Card action dispatcher
│   │   └── api.ts       # fetch wrapper
│   ├── cards/
│   │   ├── registry.ts  # card_type → renderer 映射
│   │   └── ...          # 13 种 card renderer
│   └── views/
└── src-tauri/
    ├── Cargo.toml
    ├── tauri.conf.json
    ├── build.rs
    └── src/main.rs
```

## 参考

- [MVP Agent 卡片协议](../../docs/kaoyan-agent/architecture/mvp_agent_protocol.md)
- [13 种卡片 JSON Schema](../../docs/kaoyan-agent/architecture/card_schemas/)
