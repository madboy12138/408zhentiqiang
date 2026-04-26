#!/usr/bin/env node
import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { spawn, spawnSync } from 'node:child_process'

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

const listenHost = readOption(['-ListenHost', '--listen-host', '--host'], '127.0.0.1')
const port = Number(readOption(['-Port', '--port'], '5173'))
const skipBuild = hasFlag(['-SkipBuild', '--skip-build'])
const serverScript = path.join(repoRoot, 'scripts', 'serve-web-build.mjs')
const distEntry = path.join(repoRoot, 'apps', 'web', 'dist', 'index.html')

if (!fs.existsSync(serverScript)) {
  console.error(`[public-web-build] Static server script was not found: ${serverScript}`)
  process.exit(1)
}

if (!skipBuild) {
  const build = spawnSync('npm', ['--workspace', 'apps/web', 'run', 'build'], {
    cwd: repoRoot,
    stdio: 'inherit'
  })
  if (build.error) {
    throw build.error
  }
  if (build.status !== 0) {
    process.exit(build.status ?? 1)
  }
}

if (!fs.existsSync(distEntry)) {
  console.error(`[public-web-build] Build output was not found: ${distEntry}`)
  process.exit(1)
}

console.log(`[public-web-build] host=${listenHost}`)
console.log(`[public-web-build] port=${port}`)
console.log(`[public-web-build] dist=${distEntry}`)

const child = spawn(process.execPath, [serverScript], {
  cwd: repoRoot,
  env: {
    ...process.env,
    PUBLIC_WEB_HOST: listenHost,
    PUBLIC_WEB_PORT: String(port),
    PUBLIC_BACKEND_HOST: '127.0.0.1',
    PUBLIC_BACKEND_PORT: '8000'
  },
  stdio: 'inherit'
})

child.on('error', (error) => {
  console.error(`[public-web-build] failed to start: ${error.message}`)
  process.exit(1)
})

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})
