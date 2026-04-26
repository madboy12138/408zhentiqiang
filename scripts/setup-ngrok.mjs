#!/usr/bin/env node
import process from 'node:process'
import { spawnSync } from 'node:child_process'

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

function resolveNgrokCommand() {
  return 'ngrok'
}

const authtoken = String(readOption(['-Authtoken', '--authtoken']) || '').trim()
if (!authtoken) {
  console.error('[ngrok-auth] Authtoken must not be empty.')
  process.exit(1)
}

const result = spawnSync(resolveNgrokCommand(), ['config', 'add-authtoken', authtoken], {
  stdio: 'inherit'
})

if (result.error) {
  console.error('[ngrok-auth] ngrok was not found. Install it first.')
  process.exit(1)
}

process.exit(result.status ?? 0)
