#!/usr/bin/env node
import path from 'node:path'
import process from 'node:process'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'

const scriptsDir = path.dirname(fileURLToPath(import.meta.url))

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

function readRepeatedOption(names) {
  const normalizedNames = names.map((name) => name.toLowerCase())
  const values = []
  for (let index = 2; index < process.argv.length; index += 1) {
    const current = process.argv[index]
    if (!normalizedNames.includes(current.toLowerCase())) continue
    const nextValue = process.argv[index + 1]
    if (nextValue && !nextValue.startsWith('-')) {
      values.push(nextValue)
      index += 1
    }
  }
  return values
}

function hasFlag(names) {
  const normalizedNames = new Set(names.map((name) => name.toLowerCase()))
  return process.argv.slice(2).some((arg) => normalizedNames.has(arg.toLowerCase()))
}

function normalizeOrigin(value) {
  return String(value || '').trim().replace(/\/+$/, '')
}

const defaultOrigins = ['http://127.0.0.1:5173', 'http://127.0.0.1:5174']
const frontendOrigins = readRepeatedOption(['-FrontendOrigin', '--frontend-origin'])
const normalizedOrigins = Array.from(new Set([...defaultOrigins, ...frontendOrigins].map(normalizeOrigin).filter(Boolean)))

if (normalizedOrigins.length === 0) {
  console.error('[public-backend] At least one allowed origin is required.')
  process.exit(1)
}

const args = [path.join(scriptsDir, 'start-backend.mjs')]
const port = readOption(['-Port', '--port'])
const listenHost = readOption(['-ListenHost', '--listen-host', '--host'])
if (port) args.push('--port', port)
if (listenHost) args.push('--host', listenHost)
if (hasFlag(['-NoReload', '--no-reload'])) args.push('--no-reload')

console.log(`[public-backend] CORS_ORIGINS=${normalizedOrigins.join(',')}`)
if (listenHost || port) {
  console.log(`[public-backend] listen=http://${listenHost || '127.0.0.1'}:${port || '8000'}`)
}

const result = spawnSync(process.execPath, args, {
  cwd: process.cwd(),
  env: {
    ...process.env,
    CORS_ORIGINS: normalizedOrigins.join(',')
  },
  stdio: 'inherit'
})

if (result.error) {
  throw result.error
}

process.exit(result.status ?? 0)
