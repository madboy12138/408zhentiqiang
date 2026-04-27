# Windows-WSL2 开发环境迁移方案

> 适用范围：Windows 10 (21H2+) / Windows 11 主力开发机。
> 仓库已从原生 Windows 切到 POSIX 单平台，Windows 端不再维护 `.ps1` 入口与原生 Python venv，统一通过 WSL2 进入 Linux 环境进行开发。

---

## 1. 为什么是 WSL2

`scripts/dev-stack.mjs`、`scripts/dev-processes.mjs` 走 `process.platform === 'linux'` 分支，与 macOS 共用 POSIX 代码路径（`lsof / ps / kill / SIGTERM`）。在 WSL2 中：

- 一切跟 Linux 原生一致：`node`、`python3.12`、`postgresql@16`、`alembic`、`npm run dev` 行为与 macOS 完全对等
- 启动后 Windows 浏览器访问 `http://localhost:8000 / 5173 / 5174 / 8100` 正常（WSL2 自动端口转发）
- 后续若用 GPU 跑 embedding/transformers，Windows 端 RTX 卡可被 WSL2 直接调用（CUDA on WSL）

> **不要碰 WSL1**。WSL1 是系统调用翻译层，不兼容许多 Linux 内核能力（systemd、Docker、postgres 部分功能）。

---

## 2. 安装 WSL2 + Ubuntu 24.04

PowerShell（管理员）：

```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default-version 2
```

重启后第一次启动 Ubuntu 会让你设 Linux 用户名 + 密码（这是 Linux 内的账号，与 Windows 账号无关）。装完验证：

```powershell
wsl --list --verbose
# 期望:
#   NAME            STATE           VERSION
# * Ubuntu-24.04    Running         2
```

> Ubuntu 24.04（noble）是当前推荐版本——默认 `python3` 即 3.12，`postgresql` 默认 16，正好对齐仓库当前栈，不需要装第三方仓。

---

## 3. 配 `.wslconfig`（限制资源占用）

WSL2 默认会贪占 Windows 一半内存。在 Windows 用户目录下建 `%USERPROFILE%\.wslconfig`：

```ini
[wsl2]
memory=8GB
swap=4GB
processors=8
localhostForwarding=true
```

数值按机器规格调。改完 PowerShell 跑 `wsl --shutdown` 让它生效。

---

## 4. 启用 systemd

WSL2 默认 systemd 关，但 PostgreSQL、ssh-agent 等用 systemd 管理远比手动 `pg_ctl` 顺手。在 WSL 内：

```bash
sudo tee /etc/wsl.conf <<'EOF'
[boot]
systemd=true

[interop]
appendWindowsPath=false
EOF
```

`appendWindowsPath=false` 阻止 Windows PATH 污染 Linux PATH（避免 `python` 不小心解析成 Win 端的某个 exe）。

PowerShell 跑 `wsl --shutdown` 重进 WSL，验证：

```bash
ps -p 1 -o comm=     # 期望输出 systemd
```

---

## 5. 装系统依赖

WSL 内：

```bash
sudo apt update
sudo apt install -y \
  build-essential \
  curl git ca-certificates \
  python3.12 python3.12-venv python3-pip \
  postgresql-16 postgresql-contrib \
  lsof
```

启动 postgres：

```bash
sudo systemctl enable --now postgresql
sudo -u postgres createuser --superuser $USER     # 用当前 Linux 用户接管
createdb zhentiqiang                              # 创建本地库
```

验证：

```bash
psql -d zhentiqiang -c '\conninfo'
```

---

## 6. 装 Node 22（nvm）

```bash
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/master/install.sh | bash
exec $SHELL -l
nvm install 22
nvm use 22
nvm alias default 22
node -v && npm -v
```

> 仓库 `package.json` 未硬约束 Node 版本，但近期 dev-stack 编排基于 Node 22 LTS 验证。本机 macOS 跑 v25.x 也无问题，不强求 22。

---

## 7. SSH key + Git 配置

**这台 WSL 单独一份 ed25519 key**（不要从 macOS 拷贝私钥）：

```bash
ssh-keygen -t ed25519 -C "2412560009@qq.com" -f ~/.ssh/id_ed25519 -N ""
cat ~/.ssh/id_ed25519.pub
```

把输出粘到 https://github.com/settings/ssh/new ，Title 建议 `WSL2-<日期>`，与 macOS 那把 key 区分。

验证：

```bash
ssh -T -o StrictHostKeyChecking=accept-new git@github.com
# 期望: Hi madboy12138! You've successfully authenticated...
```

git 全局身份：

```bash
git config --global user.name wangtao
git config --global user.email 2412560009@qq.com
git config --global init.defaultBranch main
git config --global core.autocrlf input    # 防止 Win 端编辑器误把 LF 转 CRLF
```

---

## 8. Clone 仓库到 `~/project`

> ⚠️ **不要把仓库 clone 到 `/mnt/c/...`**。Linux ↔ NTFS 跨界 IO 比 ext4 慢 10x 以上，`npm install`、`alembic upgrade`、git 操作都会变慢。

```bash
mkdir -p ~/project && cd ~/project
git clone git@github.com:madboy12138/408zhentiqiang.git
cd 408zhentiqiang
git checkout feature/kaoyan-agent
```

---

## 9. 装项目依赖

### 9.1 apps/api（FastAPI 后端）

```bash
cd apps/api
python3.12 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -r requirements.txt
deactivate
cd -
```

### 9.2 apps/agent（Agent 后端）

```bash
cd apps/agent
python3.12 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
deactivate
cd -
```

### 9.3 前端

```bash
npm install
```

---

## 10. 配 `.env` 与跑迁移

### 10.1 复制 .env 模板

```bash
cp apps/api/.env.example apps/api/.env
cp apps/agent/.env.example apps/agent/.env
```

两个 `.env` 都要把 `DATABASE_URL` 改为本机连接：

```env
DATABASE_URL=postgresql+psycopg://<linux 用户名>@127.0.0.1:5432/zhentiqiang
```

`apps/agent/.env` 还要填 `LLM_AGENT_DEFAULT_API_KEY` 等 `LLM_AGENT_*` 配置，否则 LLM 路径会失败（但 agent 进程仍能起）。

### 10.2 跑两条 alembic 链

```bash
cd apps/api && .venv/bin/alembic upgrade head && cd -
cd apps/agent && .venv/bin/alembic upgrade head && cd -
```

预期 head：
- apps/api：`0009_realign_api_with_models`
- apps/agent：随主线最新（如 `0014_onboarding_meta`）

### 10.3 导入题库

```bash
cd apps/api
.venv/bin/python scripts/import_questions.py --replace
cd -
```

---

## 11. 启动开发栈

```bash
npm run dev:doctor      # 体检：venv / DB / .env / 端口占用
npm run dev             # 同时拉 api(8000) + agent(8100) + web(5173) + admin(5174)
```

Windows 端浏览器访问：

| URL | 作用 |
|---|---|
| http://localhost:5173/ | 408 Agent 学习端 |
| http://localhost:5174/admin/ | 管理端 |
| http://localhost:8000/api/v1/health | api 健康 |
| http://localhost:8100/api/v1/healthz | agent 健康 |

---

## 12. VS Code Remote-WSL

Windows 端装 VS Code + 扩展 `Remote - WSL`。WSL 终端里：

```bash
cd ~/project/408zhentiqiang
code .
```

VS Code 自动把后端 server 装进 WSL，Windows 端只剩 UI 进程。**所有文件操作、Python interpreter、终端、调试器都在 Linux 那边跑**——这是 WSL2 推荐的开发姿势，体验近似在原生 Linux 工作。

仓库根 `.vscode/settings.json` 已不再写死 Windows Python 路径，VS Code 会自动发现 `apps/api/.venv/bin/python`。

---

## 13. 常见问题

### 13.1 关机后 WSL 进程全死

`wsl --shutdown` 或 Windows 重启后，WSL 内所有进程（postgres、dev-stack）死掉，下次进 WSL 全部重来。这是 WSL2 的 VM 特性，不是 bug。

`postgresql` 配了 systemd 自启，下次进 WSL 会自动启动；dev-stack 需要手动 `npm run dev`。

### 13.2 端口被 Windows 进程占了

WSL2 的 localhost 与 Windows 共享。如果 Windows 端某个进程也监听 5173/8000，会冲突。Windows 端 PowerShell 看：

```powershell
Get-NetTCPConnection -LocalPort 5173 -State Listen
```

### 13.3 git 拉下来的脚本是 CRLF

`.gitattributes` 已声明默认 LF。但若 Windows 端在 `/mnt/c/` 用记事本编辑过文件，可能本地变成 CRLF。永远在 WSL 内（`~/project/`）操作，不要跨界编辑。

### 13.4 ngrok

安装走 Linux 版（不要拿 Win 版的 `ngrok.exe`）：

```bash
curl -fsSL https://ngrok-agent.s3.amazonaws.com/ngrok.asc | \
  sudo tee /etc/apt/trusted.gpg.d/ngrok.asc >/dev/null
echo "deb https://ngrok-agent.s3.amazonaws.com buster main" | \
  sudo tee /etc/apt/sources.list.d/ngrok.list
sudo apt update && sudo apt install -y ngrok
```

仓库 ngrok 工作流见 [临时外网访问（ngrok）说明](临时外网访问-ngrok.md)。

### 13.5 `python` 命令没有

Ubuntu 24.04 默认只有 `python3`、`python3.12`，没有 `python` 命令。如果某些脚本写死 `python`：

```bash
sudo apt install -y python-is-python3
```

---

## 14. 双机切换 checklist

macOS 已有一套 SSH key + git config + venv；WSL2 是另一台机器。两台之间共享的只有 GitHub 仓库本身：

| 资产 | macOS 上 | WSL2 上 |
|---|---|---|
| SSH 私钥 | `~/.ssh/id_ed25519`（comment `2412560009@qq.com`） | 单独生成新 key（comment `WSL2-<日期>`） |
| GitHub 端注册 | "MacBook-Air-..." | "WSL2-..." |
| `.venv/` | 各 app 独立 | 各 app 独立（Linux ELF，不可跨平台拷贝） |
| `apps/*/.env` | gitignored 本机配置 | 重新填一份 |
| `node_modules/` | npm install 现场生成 | npm install 现场生成 |
| postgres 数据 | macOS Homebrew 实例 | WSL Ubuntu 实例 |

> 数据库内容（题库、用户、错题等）不跟 git 走，两台机器各自一份独立数据。如果需要跨机器迁数据，用 `pg_dump` / `pg_restore` 显式同步。
