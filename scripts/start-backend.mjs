#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { spawn } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'

import { resolveApiDir, resolveBackendPython } from './backend-python.mjs'
import { DEV_BACKEND_PORT, DEV_HOST, logsDir } from './dev-config.mjs'
import { getListeningEntries, isProcessRunning, killProcessTree } from './dev-processes.mjs'

const apiDir = resolveApiDir()

function readOption(names, fallback = '') {
  const normalizedNames = names.map((name) => name.toLowerCase())
  for (let index = 2; index < process.argv.length; index += 1) {
    const current = process.argv[index]
    if (!normalizedNames.includes(current.toLowerCase())) continue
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
  return process.argv.slice(2).some((arg) => normalizedNames.has(arg.toLowerCase()))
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

async function waitBackendHealth({ childPid, healthUrl, timeoutMs = 20_000 }) {
  const deadline = Date.now() + timeoutMs

  while (Date.now() < deadline) {
    if (!(await isProcessRunning(childPid))) {
      return false
    }

    try {
      const response = await fetch(healthUrl, {
        signal: AbortSignal.timeout(2_000)
      })
      if (response.ok) {
        return true
      }
    } catch {
    }

    await delay(500)
  }

  return false
}

async function main() {
  const port = Number(readOption(['-Port', '--port'], String(DEV_BACKEND_PORT)))
  const listenHost = readOption(['-ListenHost', '--listen-host', '--host'], DEV_HOST)
  const noReload = hasFlag(['-NoReload', '--no-reload'])

  if (!Number.isInteger(port) || port <= 0) {
    throw new Error('Port must be a positive integer.')
  }

  const [existingListener] = await getListeningEntries([port])
  if (existingListener) {
    throw new Error(
      [
        `Port ${port} is already in use by ${formatListener(existingListener)}.`,
        'If this is the repo backend, run npm run dev:api:stop and try again.',
        'Otherwise, stop the existing service or choose another port.'
      ].join('\n')
    )
  }

  fs.mkdirSync(logsDir, { recursive: true })
  const stdoutLog = path.join(logsDir, `backend-${port}.out.log`)
  const stderrLog = path.join(logsDir, `backend-${port}.err.log`)
  const stdoutFd = fs.openSync(stdoutLog, 'a')
  const stderrFd = fs.openSync(stderrLog, 'a')
  const healthUrl = `http://${listenHost}:${port}/api/v1/health`
  const args = ['-m', 'uvicorn', 'app.main:app', '--host', listenHost, '--port', String(port)]

  if (!noReload) {
    args.push('--reload')
  }

  mergeLocalNoProxy()

  const child = spawn(resolveBackendPython(apiDir), args, {
    cwd: apiDir,
    env: {
      ...process.env,
      PYTHONUNBUFFERED: '1'
    },
    detached: true,
    stdio: ['ignore', stdoutFd, stderrFd],
    windowsHide: true
  })
  child.unref()

  const ready = await waitBackendHealth({ childPid: child.pid, healthUrl })
  if (!ready) {
    await killProcessTree(child.pid)
    throw new Error(
      [
        `Backend failed to become healthy on ${healthUrl}.`,
        `stdout: ${stdoutLog}`,
        `stderr: ${stderrLog}`
      ].join('\n')
    )
  }

  console.log(`Backend started on http://${listenHost}:${port}`)
  console.log(`PID: ${child.pid}`)
  console.log(`health: ${healthUrl}`)
  console.log(`stdout: ${stdoutLog}`)
  console.log(`stderr: ${stderrLog}`)
}

main().catch((error) => {
  console.error(`[start-backend] ${error instanceof Error ? error.message : String(error)}`)
  process.exit(1)
})
