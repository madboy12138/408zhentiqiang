# 临时外网访问（ngrok）

这份说明用于把本机学习端临时暴露给外网用户访问，默认方案基于 `ngrok`。

适用场景：

- 给朋友、测试同学或老师临时试用
- 远程演示当前开发中的页面
- 不想正式部署，只想临时开放几个小时

不建议用于长期正式上线。

## 推荐模式

优先使用“生产静态文件模式”，只在确实需要热更新时才退回 Vite 开发模式。

- 生产静态文件模式
  - 先构建 `apps/web/dist`
  - 本地用单入口静态服务承接学习端页面
  - `/api` 和静态资源路径继续代理到本机后端
  - 更适合外网演示，性能明显好于 Vite 开发服
- Vite 开发模式
  - 仍然适合本地改一边看一边调
  - 但通过 `ngrok` 对外时通常会更慢

## 为什么要用这套脚本

仓库默认开发链路是固定本机回环地址：

- 后端默认监听 `127.0.0.1:8000`
- 学习端默认监听 `127.0.0.1:5173`
- `npm run dev` 会强制学习端回连 `http://127.0.0.1:8000`

因此临时外网访问不能直接用 `npm run dev`，需要改用仓库里的公网辅助脚本。

## 前置条件

1. 已安装依赖：

```powershell
npm install
```

2. 已安装并登录 `ngrok`：

```powershell
npm run dev:ngrok:auth -- -Authtoken <你的 ngrok token>
```

3. 本地后端数据库和基础数据已经能正常启动。

## 推荐流程（生产静态文件）

以下命令都从仓库根目录执行：`d:\StudyProgram\408zhentiqiang`

### 1. 先启动本机后端

先单开一个终端：

```powershell
npm run dev:api:public
```

这一步会先用本机默认白名单启动后端，方便后续让 `ngrok` 把本地 `8000` 转出去。

### 2. 构建并启动学习端生产静态服务

再开一个终端：

```powershell
npm run dev:web:public:dist
```

这个命令会先构建学习端，再在本机 `127.0.0.1:5173` 启动单入口静态服务：

- 页面资源直接从 `apps/web/dist` 返回
- `/api/v1/*`
- `/question-assets/*`
- `/guide-assets/*`
- `/uploads/*`

都会自动代理到本机后端，因此不需要再单独给后端开一个公网地址，也不需要再把前端构建到某个固定公网域名。

### 3. 为学习端创建公网入口

第三个终端执行：

```powershell
npm run dev:ngrok:web
```

记下 `Forwarding` 里的 HTTPS 地址，例如：

```text
https://web-demo.ngrok-free.app
```

### 4. 把学习端地址发给外部用户

用户访问：

```text
https://web-demo.ngrok-free.app/practice
```

如果你要从模考入口开始，也可以发：

```text
https://web-demo.ngrok-free.app/mock-exam
```

## 常用命令清单

```powershell
npm run dev:ngrok:auth -- -Authtoken <你的 ngrok token>
npm run dev:api:public
npm run dev:web:public:dist
npm run dev:ngrok:web
npm run dev:api:stop
```

## 注意事项

- 不要在这个场景里用 `npm run dev`，它会把学习端重新固定回本地后端。
- `ngrok` 免费域名每次启动可能变化，但生产静态文件模式默认同源访问 API，因此通常不需要为新域名重新构建学习端。
- 当前仓库存在 SSE 流式接口，推荐优先使用 `ngrok`，不要默认换成随手的静态网页隧道工具。
- 不建议把管理端暴露给外网，尤其是保留开发管理员账号时。
- 如果后端健康检查失败，先看 `artifacts/logs/backend-8000.out.log` 和 `artifacts/logs/backend-8000.err.log`。

## 故障排查

### 学习端能打开，但接口报跨域

如果你走的是“生产静态文件模式”，正常不应再遇到这个问题；因为前端和 API 会走同一个公网域名。

如果你走的是旧的 Vite 开发模式，通常说明后端没有放行当前学习端公网域名。重新执行：

```powershell
npm run dev:api:stop
npm run dev:api:public -- -FrontendOrigin https://当前最新的学习端域名
```

### 页面能打开，但请求还在打 `127.0.0.1:8000`

通常说明学习端不是通过生产静态文件模式重新构建，或者仍然跑在旧的 Vite 开发服上。优先重新执行：

```powershell
npm run dev:web:public:dist
```

### `ngrok` 命令找不到

确认：

- 已安装 `ngrok`
- `ngrok.exe` 已加入系统 `PATH`
- 已执行 `npm run dev:ngrok:auth -- -Authtoken <token>`
