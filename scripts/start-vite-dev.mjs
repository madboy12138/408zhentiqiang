import { spawn } from 'node:child_process'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const DEFAULT_API_BASE_URL = 'http://127.0.0.1:8000'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
const repoRoot = path.resolve(__dirname, '..')

const [, , workspaceArg, ...viteArgs] = process.argv

if (!workspaceArg) {
  console.error('Usage: node ./scripts/start-vite-dev.mjs <workspace-path> [...viteArgs]')
  process.exit(1)
}

const workspaceDir = path.resolve(repoRoot, workspaceArg)
const viteBinPath = path.resolve(repoRoot, 'node_modules', 'vite', 'bin', 'vite.js')
const env = {
  ...process.env,
  VITE_API_BASE_URL: String(process.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL).trim() || DEFAULT_API_BASE_URL
}

// Playwright E2E 会显式注入 VITE_API_BASE_URL；普通开发不应该意外复用残留的临时后端端口。
delete env.PLAYWRIGHT_BACKEND_BASE_URL
delete env.PLAYWRIGHT_BACKEND_PORT

const child = spawn(process.execPath, [viteBinPath, ...viteArgs], {
  cwd: workspaceDir,
  env,
  stdio: 'inherit'
})

child.on('error', (error) => {
  console.error(`Failed to start Vite in ${workspaceDir}: ${error.message}`)
  process.exit(1)
})

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})
