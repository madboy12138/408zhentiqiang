#!/usr/bin/env node
import process from 'node:process'

import { resolveApiDir } from './backend-python.mjs'
import { DEV_BACKEND_PORT } from './dev-config.mjs'
import { getListeningEntries, getProcessEntries, killProcessTree } from './dev-processes.mjs'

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

function normalizeText(value = '') {
  return String(value || '')
    .replace(/\\/g, '/')
    .toLowerCase()
}

function includesCI(haystack, needle) {
  return normalizeText(haystack).includes(normalizeText(needle))
}

function isRepoBackendProcess(processInfo, port) {
  const commandLine = processInfo.commandLine || ''
  const executablePath = processInfo.executablePath || ''
  const hasRepoPath = includesCI(commandLine, apiDir) || includesCI(executablePath, apiDir)

  return (
    hasRepoPath &&
    includesCI(commandLine, 'uvicorn') &&
    includesCI(commandLine, 'app.main:app') &&
    includesCI(commandLine, `--port ${port}`)
  )
}

function formatListener(listener) {
  if (!listener) return 'unknown'
  const name = listener.name || 'unknown'
  const commandLine = String(listener.commandLine || 'unknown').replace(/\s+/g, ' ').trim()
  return `PID ${listener.processId} (${name}) ${commandLine}`
}

async function main() {
  const port = Number(readOption(['-Port', '--port'], String(DEV_BACKEND_PORT)))
  if (!Number.isInteger(port) || port <= 0) {
    throw new Error('Port must be a positive integer.')
  }

  const [listener] = await getListeningEntries([port])
  if (!listener) {
    console.log(`No listening service was found on port ${port}.`)
    return
  }

  if (!isRepoBackendProcess(listener, port)) {
    throw new Error(
      [
        `Port ${port} is occupied by ${formatListener(listener)}, but it does not look like this repo's backend.`,
        'Refusing to stop it automatically.'
      ].join('\n')
    )
  }

  const backendProcesses = (await getProcessEntries()).filter((processInfo) => isRepoBackendProcess(processInfo, port))
  const processIds = Array.from(new Set([listener.processId, ...backendProcesses.map((item) => item.processId)]))

  await Promise.all(processIds.map((pid) => killProcessTree(pid)))
  console.log(`Stopped backend process on port ${port}.`)
  console.log(`PIDs: ${processIds.join(', ')}`)
}

main().catch((error) => {
  console.error(`[stop-backend] ${error instanceof Error ? error.message : String(error)}`)
  process.exit(1)
})
