#!/usr/bin/env node
import process from 'node:process'
import { spawn } from 'node:child_process'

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

const port = Number(readOption(['-Port', '--port']))
const listenHost = readOption(['-ListenHost', '--listen-host', '--host'], '127.0.0.1')
const domain = readOption(['-Domain', '--domain'])

if (!Number.isInteger(port) || port <= 0) {
  console.error('[ngrok] Port must be a positive integer.')
  process.exit(1)
}

const targetUrl = `http://${listenHost}:${port}`
const ngrokArgs = ['http', targetUrl]
if (domain) {
  ngrokArgs.push('--domain', domain)
}

console.log(`[ngrok] target=${targetUrl}`)
if (domain) {
  console.log(`[ngrok] requested-domain=${domain}`)
}

const child = spawn('ngrok', ngrokArgs, {
  stdio: 'inherit'
})

child.on('error', () => {
  console.error("[ngrok] ngrok was not found in PATH. Install it first, then run 'ngrok config add-authtoken <token>'.")
  process.exit(1)
})

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})
