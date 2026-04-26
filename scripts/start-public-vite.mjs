#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { spawn } from 'node:child_process'
import { repoRoot } from './dev-config.mjs'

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

const workspace = readOption(['-Workspace', '--workspace'])
const apiBaseUrl = readOption(['-ApiBaseUrl', '--api-base-url'])
const listenHost = readOption(['-ListenHost', '--listen-host', '--host'], '127.0.0.1')
const port = Number(readOption(['-Port', '--port'], '0'))
const strictPort = hasFlag(['-StrictPort', '--strict-port'])

if (!workspace) {
  console.error('[public-vite] Workspace is required.')
  process.exit(1)
}

const resolvedApiBaseUrl = String(apiBaseUrl || '').trim().replace(/\/+$/, '')
if (!resolvedApiBaseUrl) {
  console.error('[public-vite] ApiBaseUrl must not be empty.')
  process.exit(1)
}

if (!/^https?:\/\//.test(resolvedApiBaseUrl)) {
  console.error('[public-vite] ApiBaseUrl must start with http:// or https:// .')
  process.exit(1)
}

const normalizedWorkspace = workspace.replace(/\\/g, '/')
const workspaceDir = path.resolve(repoRoot, normalizedWorkspace)
const viteBin = path.resolve(repoRoot, 'node_modules', 'vite', 'bin', 'vite.js')

if (!fs.existsSync(workspaceDir)) {
  console.error(`[public-vite] Workspace was not found: ${workspaceDir}`)
  process.exit(1)
}

if (!fs.existsSync(viteBin)) {
  console.error(`[public-vite] Vite CLI was not found: ${viteBin}. Run npm install first.`)
  process.exit(1)
}

const viteArgs = [viteBin, '--host', listenHost]
if (Number.isInteger(port) && port > 0) {
  viteArgs.push('--port', String(port))
}
if (strictPort) {
  viteArgs.push('--strictPort')
}

console.log(`[public-vite] workspace=${normalizedWorkspace}`)
console.log(`[public-vite] host=${listenHost}`)
if (Number.isInteger(port) && port > 0) {
  console.log(`[public-vite] port=${port}`)
}
console.log(`[public-vite] VITE_API_BASE_URL=${resolvedApiBaseUrl}`)

const child = spawn(process.execPath, viteArgs, {
  cwd: workspaceDir,
  env: {
    ...process.env,
    VITE_API_BASE_URL: resolvedApiBaseUrl
  },
  stdio: 'inherit'
})

child.on('error', (error) => {
  console.error(`[public-vite] failed to start: ${error.message}`)
  process.exit(1)
})

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})
