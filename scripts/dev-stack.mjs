import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import readline from 'node:readline'
import { spawn } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

import { resolveAgentDir, resolveAgentPython, resolveApiDir, resolveBackendPython } from './backend-python.mjs'
import {
  getListeningEntries as getRawListeningEntries,
  getProcessEntries,
  isProcessRunning,
  killProcessTree
} from './dev-processes.mjs'
import {
  DEFAULT_API_BASE_URL,
  DEFAULT_AGENT_BASE_URL,
  DEV_AGENT_FRONTEND_URL,
  DEV_ADMIN_PORT,
  DEV_AGENT_HEALTH_URL,
  DEV_AGENT_PORT,
  DEV_BACKEND_PORT,
  DEV_BACKEND_HEALTH_URL,
  DEV_HOST,
  DEV_SERVICES,
  DEV_WEB_PORT,
  createViteDevEnv,
  getDevRuntimeFilePath,
  hasPlaywrightBackendEnv,
  isDefaultApiBaseUrl,
  logsDir,
  repoRoot
} from './dev-config.mjs'

const DEFAULT_COMMAND = 'start'
const apiDir = resolveApiDir()
const agentDir = resolveAgentDir()
const frontendStartScript = path.join(repoRoot, 'scripts', 'start-vite-dev.mjs')
const viteBinPath = path.join(repoRoot, 'node_modules', 'vite', 'bin', 'vite.js')
const fixedPorts = DEV_SERVICES.map((service) => service.port)

function normalizeText(value = '') {
  return String(value || '')
    .replace(/\\/g, '/')
    .toLowerCase()
}

function includesCI(haystack, needle) {
  return normalizeText(haystack).includes(normalizeText(needle))
}

function toArray(value) {
  if (!value) return []
  return Array.isArray(value) ? value : [value]
}

function truncateText(value = '', maxLength = 160) {
  const text = String(value || '').replace(/\s+/g, ' ').trim()
  if (!text) return 'unknown'
  return text.length > maxLength ? `${text.slice(0, maxLength - 3)}...` : text
}

function readDotenvValue(filePath, key) {
  if (!fs.existsSync(filePath)) {
    return ''
  }

  const prefix = `${key}=`
  for (const rawLine of fs.readFileSync(filePath, 'utf8').split(/\r?\n/)) {
    const line = rawLine.trim()
    if (!line || line.startsWith('#') || !line.startsWith(prefix)) {
      continue
    }
    let value = line.slice(prefix.length).trim()
    if (value.length >= 2 && value[0] === value[value.length - 1] && ["'", '"'].includes(value[0])) {
      value = value.slice(1, -1)
    }
    return value
  }
  return ''
}

function formatSecretFingerprint(value = '') {
  const text = String(value || '').trim()
  if (!text) {
    return '<unset>'
  }
  return `<set len=${text.length} suffix=${text.slice(-4)}>`
}

async function getListeningEntries(ports = fixedPorts) {
  const entries = await getRawListeningEntries(ports)
  if (entries.length === 0) {
    return []
  }

  // 探测 uvicorn --reload spawn 出来的子进程（命令行里带 multiprocessing.spawn + parent_pid=N），
  // 用于 isRepoUvicornReloadOrphan 判断 reload 父进程死了之后子进程还在监听端口的边缘情况。
  const allProcesses = await getProcessEntries()
  const reloadChildrenByParent = new Map()
  for (const proc of allProcesses) {
    const cmd = proc.commandLine || ''
    const match = cmd.match(/parent_pid=(\d+)/)
    if (!match) continue
    if (!cmd.includes('multiprocessing.spawn')) continue
    const parentPid = Number(match[1])
    if (!Number.isInteger(parentPid)) continue
    if (!reloadChildrenByParent.has(parentPid)) {
      reloadChildrenByParent.set(parentPid, [])
    }
    reloadChildrenByParent.get(parentPid).push({
      processId: proc.processId,
      parentProcessId: parentPid,
      name: proc.name,
      executablePath: proc.executablePath,
      commandLine: proc.commandLine
    })
  }

  return entries.map((entry) => ({
    ...entry,
    reloadChildren: reloadChildrenByParent.get(Number(entry.processId)) || []
  }))
}

async function findNonDefaultRepoBackends() {
  const allProcesses = await getProcessEntries()
  const backendConfigs = [
    { dir: apiDir, port: 8000, key: 'api' },
    { dir: agentDir, port: 8100, key: 'agent' }
  ]

  return allProcesses.filter((proc) => {
    const commandLine = proc.commandLine || ''
    const executablePath = proc.executablePath || ''
    const isRepoBackend =
      (includesCI(commandLine, 'uvicorn') && includesCI(commandLine, 'app.main:app')) ||
      includesCI(commandLine, 'start_admin_e2e_backend.py')
    if (!isRepoBackend) return false

    for (const config of backendConfigs) {
      const hasRepoPath =
        includesCI(commandLine, config.dir) || includesCI(executablePath, config.dir)
      const isDefaultPort = includesCI(commandLine, `--port ${config.port}`)
      if (hasRepoPath && !isDefaultPort) {
        return true
      }
    }
    return false
  })
}

function resolveWorkspaceDir(service) {
  return path.join(repoRoot, service.workspacePath)
}

function isRepoBackendListener(entry, service) {
  const commandLine = entry.commandLine || ''
  const executablePath = entry.executablePath || ''
  const workspaceDir = resolveWorkspaceDir(service)
  const hasRepoPath = includesCI(commandLine, workspaceDir) || includesCI(executablePath, workspaceDir)

  const isDirectRepoListener =
    (hasRepoPath || service.key === 'agent') &&
    includesCI(commandLine, 'uvicorn') &&
    includesCI(commandLine, 'app.main:app') &&
    includesCI(commandLine, `--port ${service.port}`)

  if (isDirectRepoListener) {
    return true
  }

  return isRepoUvicornReloadOrphan(entry, service)
}

function getReloadChildren(listener) {
  return toArray(listener?.reloadChildren).filter((child) => Number.isInteger(Number(child?.processId)))
}

function isRepoUvicornReloadOrphan(entry, service) {
  if (!entry || Number(entry.localPort) !== Number(service.port)) {
    return false
  }

  const listenerPid = Number(entry.processId)
  if (!Number.isInteger(listenerPid)) {
    return false
  }

  return getReloadChildren(entry).some((child) => {
    const commandLine = child.commandLine || ''
    return (
      Number(child.parentProcessId) === listenerPid &&
      includesCI(commandLine, 'multiprocessing.spawn') &&
      includesCI(commandLine, `parent_pid=${listenerPid}`)
    )
  })
}

function isRepoFrontendListener(entry, port) {
  const commandLine = entry.commandLine || ''
  return Number(entry.localPort) === Number(port) && includesCI(commandLine, viteBinPath)
}

function classifyListener(service, listener) {
  if (!listener) {
    return 'free'
  }

  if (service.type === 'backend' && isRepoBackendListener(listener, service)) {
    return 'repo'
  }

  if (service.type === 'frontend' && isRepoFrontendListener(listener, service.port)) {
    return 'repo'
  }

  return 'other'
}

async function inspectServices() {
  const listeners = await getListeningEntries()

  return DEV_SERVICES.map((service) => {
    const listener = listeners.find((entry) => entry.localPort === service.port) || null
    return {
      ...service,
      listener,
      occupancy: classifyListener(service, listener)
    }
  })
}

function formatListener(listener) {
  if (!listener) return '未监听'
  const reloadChildren = getReloadChildren(listener)
  if (!listener.commandLine && reloadChildren.length > 0) {
    const childSummary = reloadChildren
      .map((child) => `child PID ${child.processId} (${child.name || 'unknown'}) ${truncateText(child.commandLine)}`)
      .join('; ')
    return `PID ${listener.processId} (uvicorn reload parent missing) ${childSummary}`
  }
  return `PID ${listener.processId} (${listener.name || 'unknown'}) ${truncateText(listener.commandLine)}`
}

function cleanupRuntimeFiles(serviceStates) {
  for (const state of serviceStates) {
    if (state.type === 'backend') continue
    if (state.occupancy === 'repo') continue
    fs.rmSync(getDevRuntimeFilePath(state.key), { force: true })
  }
}

async function stopRepoListeners(serviceStates) {
  for (const state of serviceStates) {
    if (state.occupancy !== 'repo' || !state.listener?.processId) continue
    console.log(`[dev-stop] stopping ${state.label} listener on ${state.port}: ${formatListener(state.listener)}`)
    await killProcessTree(state.listener.processId)
    for (const child of getReloadChildren(state.listener)) {
      await killProcessTree(child.processId)
    }
  }
}

async function waitForPortsToBecomeFree(ports, timeoutMs = 10_000) {
  const deadline = Date.now() + timeoutMs

  while (Date.now() < deadline) {
    const activePorts = new Set((await getListeningEntries(ports)).map((entry) => entry.localPort))
    if (ports.every((port) => !activePorts.has(port))) {
      return
    }
    await delay(300)
  }

  throw new Error(`Timed out waiting for ports ${ports.join(', ')} to become free.`)
}

async function waitForRepoListeners(serviceKeys, timeoutMs = 20_000) {
  const deadline = Date.now() + timeoutMs

  while (Date.now() < deadline) {
    const states = await inspectServices()
    const ready = serviceKeys.every((key) => {
      const state = states.find((item) => item.key === key)
      return state?.occupancy === 'repo'
    })

    if (ready) {
      return states
    }

    await delay(300)
  }

  throw new Error(`Timed out waiting for ${serviceKeys.join(', ')} listeners to become ready.`)
}

function formatHealthFailure(health) {
  if (!health) return 'unknown'
  const elapsed = Number.isFinite(health.elapsedMs) ? ` (${health.elapsedMs}ms)` : ''
  if (health.error) return `${health.error}${elapsed}`
  if (health.status) return `HTTP ${health.status}${elapsed}${health.body ? ` ${truncateText(health.body, 120)}` : ''}`
  return `unknown${elapsed}`
}

function formatHealthStatus(health) {
  if (health?.ok) {
    const elapsed = Number.isFinite(health.elapsedMs) ? ` (${health.elapsedMs}ms)` : ''
    return `正常 ${health.status || ''}${elapsed}`.trim()
  }
  return `失败 ${formatHealthFailure(health)}`
}

async function fetchHealth(url = DEV_BACKEND_HEALTH_URL) {
  const startedAt = Date.now()
  const controller = new AbortController()
  const timeout = setTimeout(() => controller.abort(), 1_500)

  try {
    const response = await fetch(url, {
      signal: controller.signal
    })
    const payload = await response.text()
    return {
      ok: response.ok,
      status: response.status,
      body: payload.slice(0, 240),
      elapsedMs: Date.now() - startedAt
    }
  } catch (error) {
    const isAbort = error?.name === 'AbortError'
    return {
      ok: false,
      status: 0,
      error: isAbort ? 'timeout after 1500ms' : error instanceof Error ? error.message : String(error),
      elapsedMs: Date.now() - startedAt
    }
  } finally {
    clearTimeout(timeout)
  }
}

async function waitForBackendHealth(backendChild, healthUrl = DEV_BACKEND_HEALTH_URL, timeoutMs = 20_000) {
  const deadline = Date.now() + timeoutMs
  let lastHealth = null

  while (Date.now() < deadline) {
    if (backendChild.exitCode !== null) {
      throw new Error(`Backend exited before becoming healthy (exit=${backendChild.exitCode}).`)
    }

    lastHealth = await fetchHealth(healthUrl)
    if (lastHealth.ok) {
      return lastHealth
    }

    await delay(500)
  }

  throw new Error(`Backend health check did not pass within ${timeoutMs}ms. Last check: ${formatHealthStatus(lastHealth)}`)
}

function createApiStderrLineFilter() {
  let suppressingWindowsAsyncioReset = false

  return (line) => {
    const text = String(line || '')

    if (suppressingWindowsAsyncioReset) {
      if (text.includes('ConnectionResetError: [WinError 10054]')) {
        suppressingWindowsAsyncioReset = false
      }
      return null
    }

    const isKnownWindowsAsyncioReset =
      text.includes('Exception in callback _ProactorBasePipeTransport._call_connection_lost()')

    if (isKnownWindowsAsyncioReset) {
      suppressingWindowsAsyncioReset = true
      return null
    }

    return text
  }
}

function attachPrefixedLogs(stream, prefix, writer, lineFilter = null) {
  if (!stream) return
  const interfaceInstance = readline.createInterface({ input: stream })
  interfaceInstance.on('line', (line) => {
    const nextLine = typeof lineFilter === 'function' ? lineFilter(line) : line
    if (nextLine == null) {
      return
    }
    writer(`${prefix} ${nextLine}`)
  })
}

function spawnManagedProcess({ key, prefix, command, args, cwd, env }) {
  const child = spawn(command, args, {
    cwd,
    env,
    stdio: ['ignore', 'pipe', 'pipe']
  })

  attachPrefixedLogs(child.stdout, prefix, console.log)
  attachPrefixedLogs(child.stderr, prefix, console.error, key === 'api' ? createApiStderrLineFilter() : null)

  child.on('error', (error) => {
    console.error(`${prefix} failed to start: ${error.message}`)
  })

  return {
    key,
    prefix,
    child
  }
}

async function stopManagedProcesses(processes, { reason = '' } = {}) {
  const uniquePids = Array.from(
    new Set(
      processes
        .map((managed) => managed.child.pid)
        .filter((pid) => Number.isInteger(pid))
    )
  )

  if (reason) {
    console.log(`[dev] stopping services: ${reason}`)
  }

  await Promise.all(uniquePids.map((pid) => killProcessTree(pid)))
}

function printStartSummary() {
  console.log('[dev] all services are ready:')
  for (const service of DEV_SERVICES) {
    console.log(`[dev] ${service.label}: ${service.url}`)
    if (service.key === 'web') {
      console.log(`[dev] Agent 前端: ${DEV_AGENT_FRONTEND_URL}`)
    }
  }
}

function getRuntimeStatus(serviceKey, currentListenerPid) {
  const runtimeFile = getDevRuntimeFilePath(serviceKey)
  if (!fs.existsSync(runtimeFile)) {
    return {
      state: 'missing',
      filePath: runtimeFile
    }
  }

  try {
    const runtime = JSON.parse(fs.readFileSync(runtimeFile, 'utf8'))
    const isCurrent = Number(runtime.childPid) === Number(currentListenerPid)
    return {
      state: isCurrent ? 'active' : 'stale',
      filePath: runtimeFile,
      runtime
    }
  } catch (error) {
    return {
      state: 'invalid',
      filePath: runtimeFile,
      error: error instanceof Error ? error.message : String(error)
    }
  }
}

function normalizeRuntimeStatus(service, runtimeStatus) {
  if (
    (runtimeStatus.state === 'stale' || runtimeStatus.state === 'invalid') &&
    service.occupancy !== 'repo'
  ) {
    fs.rmSync(runtimeStatus.filePath, { force: true })
    return {
      state: 'missing',
      filePath: runtimeStatus.filePath,
      cleaned: true
    }
  }

  return runtimeStatus
}

function printDoctorServiceState(state) {
  console.log(`[doctor] ${state.label} ${state.port}: ${state.occupancy === 'free' ? '空闲' : formatListener(state.listener)}`)
}

async function commandDoctor() {
  const serviceStates = await inspectServices()
  const backendHealthStates = await Promise.all(
    DEV_SERVICES.filter((service) => service.type === 'backend').map(async (service) => ({
      service,
      health: await fetchHealth(service.healthUrl)
    }))
  )
  const nonDefaultBackends = await findNonDefaultRepoBackends()
  const runtimeStatuses = serviceStates
    .filter((state) => state.type === 'frontend')
    .map((state) => ({
      service: state,
      runtime: normalizeRuntimeStatus(state, getRuntimeStatus(state.key, state.listener?.processId))
    }))

  console.log('[doctor] 固定开发端口')
  for (const state of serviceStates) {
    printDoctorServiceState(state)
  }

  for (const { service, health } of backendHealthStates) {
    console.log(`[doctor] ${service.label} 健康检查: ${formatHealthStatus(health)}`)
  }
  console.log(`[doctor] 固定 API 后端地址: ${DEFAULT_API_BASE_URL}`)
  console.log(`[doctor] 固定 Agent 后端地址: ${DEFAULT_AGENT_BASE_URL}`)
  console.log(
    `[doctor] shell VITE_API_BASE_URL: ${process.env.VITE_API_BASE_URL ? process.env.VITE_API_BASE_URL : '<unset>'}`
  )
  console.log(
    `[doctor] shell VITE_AGENT_BASE_URL: ${process.env.VITE_AGENT_BASE_URL ? process.env.VITE_AGENT_BASE_URL : '<unset>'}`
  )
  console.log(
    `[doctor] shell PLAYWRIGHT_BACKEND_*: ${
      hasPlaywrightBackendEnv(process.env)
        ? `${process.env.PLAYWRIGHT_BACKEND_BASE_URL || '<unset>'} / ${process.env.PLAYWRIGHT_BACKEND_PORT || '<unset>'}`
        : '<unset>'
    }`
  )
  const agentDotenvDefaultApiKey = readDotenvValue(path.join(agentDir, '.env'), 'LLM_AGENT_DEFAULT_API_KEY')
  const shellDefaultApiKey = String(process.env.LLM_AGENT_DEFAULT_API_KEY || '').trim()
  console.log(`[doctor] shell LLM_AGENT_DEFAULT_API_KEY: ${formatSecretFingerprint(shellDefaultApiKey)}`)
  console.log(`[doctor] apps/agent/.env LLM_AGENT_DEFAULT_API_KEY: ${formatSecretFingerprint(agentDotenvDefaultApiKey)}`)
  if (agentDotenvDefaultApiKey) {
    console.log('[doctor] Agent LLM default key 来源: apps/agent/.env')
    if (shellDefaultApiKey && shellDefaultApiKey !== agentDotenvDefaultApiKey) {
      console.log('[doctor] LLM key 提示: apps/agent/.env 将覆盖 shell LLM_AGENT_DEFAULT_API_KEY')
    }
  } else if (shellDefaultApiKey) {
    console.log('[doctor] Agent LLM default key 来源: shell LLM_AGENT_DEFAULT_API_KEY')
  } else {
    console.log('[doctor] Agent LLM default key 来源: <unset>')
  }

  for (const { service, runtime } of runtimeStatuses) {
    if (runtime.state === 'active') {
      console.log(`[doctor] ${service.label} 当前目标后端: ${runtime.runtime.apiBaseUrl}`)
      console.log(`[doctor] ${service.label} 当前 Agent 后端: ${runtime.runtime.agentBaseUrl || DEFAULT_AGENT_BASE_URL}`)
      continue
    }

    if (runtime.state === 'stale') {
      const listenerHint =
        service.occupancy === 'repo'
          ? '固定端口有仓库 Vite，但 runtime childPid 不匹配'
          : '固定端口当前不是仓库 Vite'
      console.log(
        `[doctor] ${service.label} 运行时记录已过期: API=${runtime.runtime.apiBaseUrl}, Agent=${
          runtime.runtime.agentBaseUrl || DEFAULT_AGENT_BASE_URL
        }; ${listenerHint}; file=${runtime.filePath}`
      )
      continue
    }

    if (runtime.state === 'invalid') {
      const listenerHint = service.occupancy === 'repo' ? '固定端口有仓库 Vite' : '固定端口当前不是仓库 Vite'
      console.log(`[doctor] ${service.label} 运行时记录损坏: ${runtime.error}; ${listenerHint}; file=${runtime.filePath}`)
      continue
    }

    const missingHint = service.occupancy === 'repo' ? '固定端口有仓库 Vite，但未发现运行时记录' : '未发现运行时记录'
    console.log(
      `[doctor] ${service.label} 当前目标后端: ${DEFAULT_API_BASE_URL}; 当前 Agent 后端: ${DEFAULT_AGENT_BASE_URL} (${
        runtime.cleaned ? '已清理过期记录' : missingHint
      })`
    )
  }

  if (nonDefaultBackends.length > 0) {
    console.log('[doctor] 发现非默认端口的仓库后端进程:')
    for (const backend of nonDefaultBackends) {
      console.log(`[doctor] - PID ${backend.processId}: ${truncateText(backend.commandLine)}`)
    }
  }

  const hasNonRepoOccupants = serviceStates.some((state) => state.occupancy === 'other')
  const hasRepoPortMismatch = runtimeStatuses.some(
    ({ service, runtime }) =>
      runtime.state === 'stale' ||
      runtime.state === 'invalid' ||
      (service.occupancy === 'repo' && runtime.state === 'missing')
  )
  const hasFrontendTargetIssue =
    hasPlaywrightBackendEnv(process.env) ||
    runtimeStatuses.some(
      ({ runtime }) =>
        runtime.state === 'active' &&
        (!isDefaultApiBaseUrl(runtime.runtime.apiBaseUrl) ||
          String(runtime.runtime.agentBaseUrl || DEFAULT_AGENT_BASE_URL).replace(/\/+$/, '') !== DEFAULT_AGENT_BASE_URL)
    ) ||
    nonDefaultBackends.length > 0
  const hasBackendHealthIssue = backendHealthStates.some(({ health }) => !health.ok)
  const hasRunningRepoBackend = serviceStates.some((state) => state.type === 'backend' && state.occupancy === 'repo')

  let conclusion = '正常'
  let suggestion = '可以直接运行 npm run dev 启动固定端口开发栈。'

  if (hasNonRepoOccupants) {
    conclusion = '非仓库进程占端口'
    suggestion = `请先停止占用 ${fixedPorts.join('/')} 的外部程序，再重新执行 npm run dev。`
  } else if (hasBackendHealthIssue && hasRunningRepoBackend) {
    conclusion = '仓库残余进程已占端口'
    suggestion = '先执行 npm run dev:stop 清理残余进程，再重新执行 npm run dev。'
  } else if (hasBackendHealthIssue) {
    conclusion = '后端未就绪'
    suggestion = '请先执行 npm run dev，确认 API 与 Agent 后端健康检查都可访问。'
  } else if (hasFrontendTargetIssue || hasRepoPortMismatch) {
    conclusion = '前端目标后端异常'
    suggestion = '请优先使用 npm run dev；如仍异常，先执行 npm run dev:stop 再重启。'
  }

  console.log(`[doctor] 结论: ${conclusion}`)
  console.log(`[doctor] 建议: ${suggestion}`)
}

async function commandStop() {
  const serviceStates = await inspectServices()
  const repoStates = serviceStates.filter((state) => state.occupancy === 'repo')
  let stopError = null

  try {
    if (repoStates.length === 0) {
      console.log(`[dev-stop] no repo listeners are occupying ${fixedPorts.join('/')}.`)
    } else {
      await stopRepoListeners(repoStates)
      await waitForPortsToBecomeFree(repoStates.map((state) => state.port))
    }
  } catch (error) {
    stopError = error
  }

  const refreshedStates = await inspectServices()
  cleanupRuntimeFiles(refreshedStates)

  for (const state of refreshedStates.filter((item) => item.occupancy === 'other')) {
    console.log(`[dev-stop] ${state.label} ${state.port} is occupied by a non-repo process: ${formatListener(state.listener)}`)
  }

  if (stopError) {
    throw stopError
  }
}

async function commandStart() {
  const serviceStates = await inspectServices()
  const nonRepoStates = serviceStates.filter((state) => state.occupancy === 'other')
  if (nonRepoStates.length > 0) {
    console.error('[dev] cannot take over fixed ports because non-repo processes are listening:')
    for (const state of nonRepoStates) {
      console.error(`[dev] - ${state.label} ${state.port}: ${formatListener(state.listener)}`)
    }
    process.exit(1)
  }

  const repoStates = serviceStates.filter((state) => state.occupancy === 'repo')
  if (repoStates.length > 0) {
    console.log('[dev] cleaning up repo listeners on fixed ports before restart...')
    await stopRepoListeners(repoStates)
    await waitForPortsToBecomeFree(repoStates.map((state) => state.port))
  }

  fs.mkdirSync(logsDir, { recursive: true })

  const managedProcesses = []
  let shuttingDown = false

  const handleSignal = async (signal) => {
    if (shuttingDown) return
    shuttingDown = true
    await stopManagedProcesses(managedProcesses, { reason: signal })
    process.exit(0)
  }

  process.on('SIGINT', () => {
    void handleSignal('SIGINT')
  })
  process.on('SIGTERM', () => {
    void handleSignal('SIGTERM')
  })

  const backendManaged = spawnManagedProcess({
    key: 'api',
    prefix: '[api]',
    command: resolveBackendPython(apiDir),
    args: ['-m', 'uvicorn', 'app.main:app', '--host', DEV_HOST, '--port', String(DEV_BACKEND_PORT), '--reload'],
    cwd: apiDir,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1'
    }
  })
  managedProcesses.push(backendManaged)

  try {
    await waitForBackendHealth(backendManaged.child, DEV_BACKEND_HEALTH_URL)
  } catch (error) {
    console.error(`[dev] backend failed to become healthy: ${error instanceof Error ? error.message : String(error)}`)
    shuttingDown = true
    await stopManagedProcesses(managedProcesses, { reason: 'backend startup failed' })
    process.exit(1)
  }

  const agentManaged = spawnManagedProcess({
    key: 'agent',
    prefix: '[agent]',
    command: resolveAgentPython(agentDir),
    args: ['-m', 'uvicorn', 'app.main:app', '--host', DEV_HOST, '--port', String(DEV_AGENT_PORT), '--reload'],
    cwd: agentDir,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1'
    }
  })
  managedProcesses.push(agentManaged)

  try {
    await waitForBackendHealth(agentManaged.child, DEV_AGENT_HEALTH_URL)
  } catch (error) {
    console.error(`[dev] agent failed to become healthy: ${error instanceof Error ? error.message : String(error)}`)
    shuttingDown = true
    await stopManagedProcesses(managedProcesses, { reason: 'agent startup failed' })
    process.exit(1)
  }

  const frontendEnv = createViteDevEnv(process.env, {
    forceDefaultApiBase: true,
    forceDefaultAgentBase: true
  })

  const webManaged = spawnManagedProcess({
    key: 'web',
    prefix: '[web]',
    command: process.execPath,
    args: [frontendStartScript, 'apps/web', '--host', DEV_HOST, '--port', String(DEV_WEB_PORT), '--strictPort'],
    cwd: repoRoot,
    env: frontendEnv
  })
  managedProcesses.push(webManaged)

  const adminManaged = spawnManagedProcess({
    key: 'admin',
    prefix: '[admin]',
    command: process.execPath,
    args: [frontendStartScript, 'apps/admin', '--host', DEV_HOST, '--port', String(DEV_ADMIN_PORT), '--strictPort'],
    cwd: repoRoot,
    env: frontendEnv
  })
  managedProcesses.push(adminManaged)

  try {
    await waitForRepoListeners(['web', 'admin'])
  } catch (error) {
    console.error(`[dev] frontend startup failed: ${error instanceof Error ? error.message : String(error)}`)
    shuttingDown = true
    await stopManagedProcesses(managedProcesses, { reason: 'frontend startup failed' })
    process.exit(1)
  }

  printStartSummary()

  const exitSignals = managedProcesses.map(
    (managed) =>
      new Promise((resolve) => {
        managed.child.once('exit', (code, signal) => {
          resolve({
            key: managed.key,
            code,
            signal
          })
        })
      })
  )

  const firstExit = await Promise.race(exitSignals)
  if (shuttingDown) {
    return
  }

  shuttingDown = true
  console.error(
    `[dev] ${firstExit.key} exited unexpectedly (${firstExit.signal || firstExit.code || 'unknown'}), stopping the remaining services.`
  )
  await stopManagedProcesses(managedProcesses, { reason: `${firstExit.key} exited` })
  process.exit(Number(firstExit.code || 1))
}

async function main() {
  const command = String(process.argv[2] || DEFAULT_COMMAND).trim().toLowerCase()

  if (command === 'start') {
    await commandStart()
    return
  }

  if (command === 'stop') {
    await commandStop()
    return
  }

  if (command === 'doctor') {
    await commandDoctor()
    return
  }

  throw new Error(`Unknown dev-stack command: ${command}`)
}

main().catch((error) => {
  console.error(`[dev] ${error instanceof Error ? error.message : String(error)}`)
  process.exit(1)
})
