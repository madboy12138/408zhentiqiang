#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { spawn } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

import { resolveAgentDir, resolveAgentPython, resolveApiDir, resolveBackendPython } from './backend-python.mjs'
import { DEV_HOST, DEV_SERVICES, logsDir } from './dev-config.mjs'
import { getListeningEntries, getProcessEntries, isProcessRunning, killProcessTree } from './dev-processes.mjs'

const apiDir = resolveApiDir()
const agentDir = resolveAgentDir()

const BACKEND_SERVICES = {
  api: {
    ...DEV_SERVICES.find((service) => service.key === 'api'),
    workspaceDir: apiDir,
    resolvePython: () => resolveBackendPython(apiDir),
    logName: 'api',
    serviceName: 'API 后端'
  },
  agent: {
    ...DEV_SERVICES.find((service) => service.key === 'agent'),
    workspaceDir: agentDir,
    resolvePython: () => resolveAgentPython(agentDir),
    logName: 'agent',
    serviceName: 'Agent 后端'
  }
}

function usage() {
  return [
    'Usage: node ./scripts/dev-backend.mjs <api|agent> <start|stop|logs> [options]',
    '',
    'Options:',
    '  --host <host>       Listen host, default 127.0.0.1',
    '  --port <port>       Listen port, default service fixed port',
    '  --no-reload         Disable uvicorn reload for start',
    '  --reload            Enable uvicorn reload for logs mode'
  ].join('\n')
}

function readOption(names, fallback = '') {
  const normalizedNames = names.map((name) => name.toLowerCase())
  for (let index = 4; index < process.argv.length; index += 1) {
    const current = process.argv[index]
    if (!normalizedNames.includes(String(current || '').toLowerCase())) continue
    const nextValue = process.argv[index + 1]
    if (!nextValue || nextValue.startsWith('-')) {
      return fallback
    }
    return nextValue
  }

  return fallback
}

function hasFlag(names) {
  const normalizedNames = new Set(names.map((name) => name.toLowerCase()))
  return process.argv.slice(4).some((arg) => normalizedNames.has(String(arg || '').toLowerCase()))
}

function normalizeText(value = '') {
  return String(value || '')
    .replace(/\\/g, '/')
    .toLowerCase()
}

function includesCI(haystack, needle) {
  return normalizeText(haystack).includes(normalizeText(needle))
}

function mergeLocalNoProxy() {
  const current = String(process.env.NO_PROXY || process.env.no_proxy || '')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean)
  const merged = Array.from(new Set([...current, '127.0.0.1', 'localhost']))
  process.env.NO_PROXY = merged.join(',')
  process.env.no_proxy = process.env.NO_PROXY
}

function formatListener(listener) {
  if (!listener) return 'unknown'
  const name = listener.name || 'unknown'
  const commandLine = String(listener.commandLine || 'unknown').replace(/\s+/g, ' ').trim()
  return `PID ${listener.processId} (${name}) ${commandLine}`
}

function serviceHealthPath(service) {
  try {
    return new URL(service.healthUrl).pathname
  } catch {
    return service.key === 'agent' ? '/api/v1/healthz' : '/api/v1/health'
  }
}

function buildHealthUrl(service, host, port) {
  return `http://${host}:${port}${serviceHealthPath(service)}`
}

function buildUvicornArgs({ host, port, reload }) {
  const args = ['-m', 'uvicorn', 'app.main:app', '--host', host, '--port', String(port)]
  if (reload) {
    args.push('--reload')
  }
  return args
}

function isRepoBackendProcess(processInfo, service, port) {
  const commandLine = processInfo.commandLine || ''
  const executablePath = processInfo.executablePath || ''
  const hasRepoPath =
    includesCI(commandLine, service.workspaceDir) || includesCI(executablePath, service.workspaceDir)

  return (
    hasRepoPath &&
    includesCI(commandLine, 'uvicorn') &&
    includesCI(commandLine, 'app.main:app') &&
    includesCI(commandLine, `--port ${port}`)
  )
}

async function assertPortAvailable(service, port) {
  const [existingListener] = await getListeningEntries([port])
  if (!existingListener) return

  throw new Error(
    [
      `${service.serviceName} 端口 ${port} 已被占用: ${formatListener(existingListener)}.`,
      `如果这是本仓库的 ${service.serviceName}，请先运行 npm run dev:${service.key}:stop。`,
      '否则请停止外部进程后重试。'
    ].join('\n')
  )
}

function formatHealthFailure(health) {
  if (!health) return 'unknown'
  const elapsed = Number.isFinite(health.elapsedMs) ? ` after ${health.elapsedMs}ms` : ''
  if (health.error) return `${health.error}${elapsed}`
  if (health.status) return `HTTP ${health.status}${elapsed}${health.body ? ` ${health.body}` : ''}`
  return `unhealthy${elapsed}`
}

async function fetchHealth(url, timeoutMs = 2_000) {
  const startedAt = Date.now()
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), timeoutMs)

  try {
    const response = await fetch(url, {
      signal: controller.signal
    })
    const body = await response.text()
    return {
      ok: response.ok,
      status: response.status,
      body: body.slice(0, 240),
      elapsedMs: Date.now() - startedAt
    }
  } catch (error) {
    const isAbort = error?.name === 'AbortError'
    return {
      ok: false,
      status: 0,
      error: isAbort ? `timeout after ${timeoutMs}ms` : error instanceof Error ? error.message : String(error),
      elapsedMs: Date.now() - startedAt
    }
  } finally {
    clearTimeout(timeout)
  }
}

async function waitBackendHealth({ childPid, healthUrl, timeoutMs = 20_000 }) {
  const deadline = Date.now() + timeoutMs
  let lastHealth = null

  while (Date.now() < deadline) {
    if (!(await isProcessRunning(childPid))) {
      return {
        ok: false,
        error: 'process exited before becoming healthy'
      }
    }

    lastHealth = await fetchHealth(healthUrl)
    if (lastHealth.ok) {
      return lastHealth
    }

    await delay(500)
  }

  return {
    ...(lastHealth || {}),
    ok: false,
    error: `health check did not pass within ${timeoutMs}ms${lastHealth?.error ? `; last error: ${lastHealth.error}` : ''}`
  }
}

async function startForeground(service, { host, port, reload }) {
  await assertPortAvailable(service, port)
  mergeLocalNoProxy()

  const child = spawn(service.resolvePython(), buildUvicornArgs({ host, port, reload }), {
    cwd: service.workspaceDir,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1'
    },
    stdio: 'inherit'
  })

  let shuttingDown = false
  const stopChild = async (reason) => {
    if (shuttingDown) return
    shuttingDown = true
    if (reason) {
      console.log(`[dev-backend] stopping ${service.serviceName}: ${reason}`)
    }
    await killProcessTree(child.pid)
  }

  process.on('SIGINT', () => {
    void stopChild('SIGINT').then(() => process.exit(0))
  })
  process.on('SIGTERM', () => {
    void stopChild('SIGTERM').then(() => process.exit(0))
  })

  const healthUrl = buildHealthUrl(service, host, port)
  const health = await waitBackendHealth({ childPid: child.pid, healthUrl })
  if (!health.ok) {
    await stopChild('startup failed')
    throw new Error(`${service.serviceName} failed to become healthy on ${healthUrl}: ${formatHealthFailure(health)}`)
  }

  console.log(`[dev-backend] ${service.serviceName} ready: http://${host}:${port}`)
  console.log(`[dev-backend] health: ${healthUrl}`)

  const exit = await new Promise((resolve) => {
    child.once('exit', (code, signal) => resolve({ code, signal }))
  })

  if (shuttingDown) return
  if (exit.signal) {
    process.kill(process.pid, exit.signal)
    return
  }
  process.exit(Number(exit.code || 0))
}

async function startDetached(service, { host, port, reload }) {
  await assertPortAvailable(service, port)
  fs.mkdirSync(logsDir, { recursive: true })
  mergeLocalNoProxy()

  const stdoutLog = path.join(logsDir, `${service.logName}-${port}.out.log`)
  const stderrLog = path.join(logsDir, `${service.logName}-${port}.err.log`)
  const stdoutFd = fs.openSync(stdoutLog, 'a')
  const stderrFd = fs.openSync(stderrLog, 'a')

  const child = spawn(service.resolvePython(), buildUvicornArgs({ host, port, reload }), {
    cwd: service.workspaceDir,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1'
    },
    detached: true,
    stdio: ['ignore', stdoutFd, stderrFd],
    windowsHide: true
  })
  child.unref()

  const healthUrl = buildHealthUrl(service, host, port)
  const health = await waitBackendHealth({ childPid: child.pid, healthUrl })
  if (!health.ok) {
    await killProcessTree(child.pid)
    throw new Error(
      [
        `${service.serviceName} failed to become healthy on ${healthUrl}: ${formatHealthFailure(health)}`,
        `stdout: ${stdoutLog}`,
        `stderr: ${stderrLog}`
      ].join('\n')
    )
  }

  console.log(`${service.serviceName} started on http://${host}:${port}`)
  console.log(`PID: ${child.pid}`)
  console.log(`health: ${healthUrl}`)
  console.log(`stdout: ${stdoutLog}`)
  console.log(`stderr: ${stderrLog}`)
}

async function stopService(service, { port }) {
  const [listener] = await getListeningEntries([port])
  if (!listener) {
    console.log(`No listening ${service.serviceName} was found on port ${port}.`)
    return
  }

  if (!isRepoBackendProcess(listener, service, port)) {
    throw new Error(
      [
        `Port ${port} is occupied by ${formatListener(listener)}, but it does not look like this repo's ${service.serviceName}.`,
        'Refusing to stop it automatically.'
      ].join('\n')
    )
  }

  const backendProcesses = (await getProcessEntries()).filter((processInfo) =>
    isRepoBackendProcess(processInfo, service, port)
  )
  const processIds = Array.from(new Set([listener.processId, ...backendProcesses.map((item) => item.processId)]))

  await Promise.all(processIds.map((pid) => killProcessTree(pid)))
  console.log(`Stopped ${service.serviceName} on port ${port}.`)
  console.log(`PIDs: ${processIds.join(', ')}`)
}

async function main() {
  const serviceKey = String(process.argv[2] || '').trim().toLowerCase()
  const command = String(process.argv[3] || '').trim().toLowerCase()
  const service = BACKEND_SERVICES[serviceKey]

  if (!service || !['start', 'stop', 'logs'].includes(command)) {
    console.error(usage())
    process.exit(1)
  }

  const port = Number(readOption(['-Port', '--port'], String(service.port)))
  const host = readOption(['-ListenHost', '--listen-host', '--host'], DEV_HOST)
  const reload = command === 'logs' ? hasFlag(['--reload', '-Reload']) : !hasFlag(['--no-reload', '-NoReload'])

  if (!Number.isInteger(port) || port <= 0) {
    throw new Error('Port must be a positive integer.')
  }

  if (command === 'start') {
    await startForeground(service, { host, port, reload })
    return
  }

  if (command === 'logs') {
    await startDetached(service, { host, port, reload })
    return
  }

  await stopService(service, { port })
}

main().catch((error) => {
  console.error(`[dev-backend] ${error instanceof Error ? error.message : String(error)}`)
  process.exit(1)
})
