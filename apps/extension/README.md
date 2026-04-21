# kaoyan-agent-extension

Chrome MV3 浏览器插件，用于捕获 B 站王道视频观看事件并上报到 apps/agent。

对应 MVP 旅程 #3（B 站王道看网课）。

## 开发

```bash
npm install
npm run dev
```

然后在 Chrome 打开 `chrome://extensions`，开启"开发者模式"，"加载已解压的扩展"，选 `apps/extension/dist/` 目录。

## 目录

```
apps/extension/
├── manifest.json            # Chrome MV3 manifest
├── package.json
├── vite.config.ts           # @crxjs/vite-plugin
├── tsconfig.json
└── src/
    ├── background/
    │   └── index.ts         # Service Worker：token 管理、批量上报
    ├── content/
    │   ├── bilibili.ts      # B 站页面观看事件注入
    │   └── url-matcher.ts   # URL → lecture_id 映射
    └── popup/
        ├── index.html
        ├── main.ts
        └── App.vue          # 登录 / 开关
```

## 上报端点

- `POST /api/v1/events/watch`（apps/agent）
- 批量窗口 5 秒；断网走 `chrome.storage.local` 缓存

## 参考

- [MVP 旅程 #3 B 站王道](../../docs/kaoyan-agent/architecture/mvp_agent_protocol.md)
- [Web Learning Connector](../../docs/kaoyan-agent/connectors/web_learning_connector.md)
