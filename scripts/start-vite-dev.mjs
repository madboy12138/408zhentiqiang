import fs from 'node:fs'
import { spawn } from 'node:child_process'
import path from 'node:path'
import process from 'node:process'
import {
  DEFAULT_API_BASE_URL,
  DEFAULT_AGENT_BASE_URL,
  createViteDevEnv,
  devRuntimeDir,
  getDevRuntimeFilePath,
  getFrontendServiceConfig,
  repoRoot
} from './dev-config.mjs'

const [, , workspaceArg, ...viteArgs] = process.argv

if (!workspaceArg) {
  console.error('Usage: node ./scripts/start-vite-dev.mjs <workspace-path> [...viteArgs]')
  process.exit(1)
}

const workspaceDir = path.resolve(repoRoot, workspaceArg)
const viteBinPath = path.resolve(repoRoot, 'node_modules', 'vite', 'bin', 'vite.js')
const serviceConfig = getFrontendServiceConfig(workspaceArg)
const env = createViteDevEnv(process.env)
const explicitApiBaseUrl = String(process.env.VITE_API_BASE_URL || '')
  .trim()
  .replace(/\/+$/, '')
const explicitAgentBaseUrl = String(process.env.VITE_AGENT_BASE_URL || '')
  .trim()
  .replace(/\/+$/, '')
const hasPlaywrightOverride =
  String(process.env.PLAYWRIGHT_BACKEND_BASE_URL || '').trim() ||
  String(process.env.PLAYWRIGHT_BACKEND_PORT || '').trim()
const runtimeFilePath = serviceConfig ? getDevRuntimeFilePath(serviceConfig.key) : ''

function writeRuntimeFile() {
  if (!serviceConfig || !runtimeFilePath) return

  fs.mkdirSync(devRuntimeDir, { recursive: true })
  fs.writeFileSync(
    runtimeFilePath,
    JSON.stringify(
      {
        service: serviceConfig.key,
        workspacePath: serviceConfig.workspacePath,
        apiBaseUrl: env.VITE_API_BASE_URL,
        agentBaseUrl: env.VITE_AGENT_BASE_URL,
        wrapperPid: process.pid,
        childPid: child.pid,
        startedAt: new Date().toISOString()
      },
      null,
      2
    )
  )
}

function removeRuntimeFile() {
  if (!runtimeFilePath) return
  fs.rmSync(runtimeFilePath, { force: true })
}

const child = spawn(process.execPath, [viteBinPath, ...viteArgs], {
  cwd: workspaceDir,
  env,
  stdio: 'inherit'
})

console.log(`[vite-dev] workspace=${workspaceArg}`)
console.log(`[vite-dev] VITE_API_BASE_URL=${env.VITE_API_BASE_URL}`)
console.log(`[vite-dev] VITE_AGENT_BASE_URL=${env.VITE_AGENT_BASE_URL}`)

if (explicitApiBaseUrl && explicitApiBaseUrl !== DEFAULT_API_BASE_URL && !hasPlaywrightOverride) {
  console.warn(
    `[vite-dev] ignored non-default VITE_API_BASE_URL=${explicitApiBaseUrl}; normal dev is fixed to ${DEFAULT_API_BASE_URL}`
  )
}

if (explicitAgentBaseUrl && explicitAgentBaseUrl !== DEFAULT_AGENT_BASE_URL) {
  console.warn(
    `[vite-dev] using VITE_AGENT_BASE_URL=${explicitAgentBaseUrl}; normal dev default is ${DEFAULT_AGENT_BASE_URL}`
  )
}

writeRuntimeFile()

let shuttingDown = false

function shutdown(signal = 'SIGTERM') {
  if (shuttingDown) return
  shuttingDown = true
  removeRuntimeFile()
  child.kill(signal)
}

child.on('error', (error) => {
  removeRuntimeFile()
  console.error(`Failed to start Vite in ${workspaceDir}: ${error.message}`)
  process.exit(1)
})

child.on('exit', (code, signal) => {
  removeRuntimeFile()
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})

process.on('SIGINT', () => shutdown('SIGINT'))
process.on('SIGTERM', () => shutdown('SIGTERM'))
