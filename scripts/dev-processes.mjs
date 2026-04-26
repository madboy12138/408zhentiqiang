import path from 'node:path'
import process from 'node:process'
import { execFile } from 'node:child_process'
import { setTimeout as delay } from 'node:timers/promises'
import { promisify } from 'node:util'

const execFileAsync = promisify(execFile)
const isPosix = process.platform === 'darwin' || process.platform === 'linux'

export function ensureProcessInspectionAvailable() {
  if (isPosix) {
    return
  }

  throw new Error(`Unsupported platform for dev process inspection: ${process.platform}`)
}

function parseLsofRecords(stdout, port) {
  const records = []
  let current = null

  for (const rawLine of String(stdout || '').split(/\r?\n/)) {
    if (!rawLine) continue

    const field = rawLine[0]
    const value = rawLine.slice(1)
    if (field === 'p') {
      if (current?.processId) {
        records.push(current)
      }
      current = {
        localPort: port,
        processId: Number(value)
      }
      continue
    }

    if (!current) continue

    if (field === 'c') {
      current.name = value
      continue
    }

    if (field === 'n') {
      current.localAddress = parseLsofLocalAddress(value, port)
    }
  }

  if (current?.processId) {
    records.push(current)
  }

  return records.filter((record) => Number.isInteger(record.processId) && record.processId > 0)
}

function parseLsofLocalAddress(rawName, port) {
  const endpoint = String(rawName || '')
    .replace(/^TCP\s+/i, '')
    .replace(/\s+\(LISTEN\)$/i, '')
    .split('->')[0]
    .trim()
  const suffix = `:${port}`
  if (!endpoint.endsWith(suffix)) {
    return endpoint || 'unknown'
  }

  const address = endpoint.slice(0, -suffix.length)
  return address.replace(/^\[(.*)\]$/, '$1') || '*'
}

async function getPosixProcessDetails(pid, fallbackName = '') {
  let commandLine = ''
  let executablePath = ''

  try {
    const { stdout } = await execFileAsync('ps', ['-p', String(pid), '-o', 'command='], {
      encoding: 'utf8',
      maxBuffer: 1024 * 1024
    })
    commandLine = stdout.trim()
  } catch {
  }

  try {
    const { stdout } = await execFileAsync('ps', ['-p', String(pid), '-o', 'comm='], {
      encoding: 'utf8',
      maxBuffer: 1024 * 1024
    })
    executablePath = stdout.trim()
  } catch {
  }

  return {
    name: fallbackName || path.basename(executablePath || commandLine.split(/\s+/)[0] || ''),
    executablePath,
    commandLine
  }
}

async function getPosixListeningEntries(ports) {
  const entries = []

  for (const port of ports) {
    let stdout = ''
    try {
      const result = await execFileAsync(
        'lsof',
        ['-nP', `-iTCP:${port}`, '-sTCP:LISTEN', '-F', 'pcn'],
        {
          encoding: 'utf8',
          maxBuffer: 1024 * 1024
        }
      )
      stdout = result.stdout
    } catch (error) {
      if (error?.code === 'ENOENT') {
        throw new Error('lsof was not found. macOS dev process inspection requires /usr/sbin/lsof.')
      }
      if (Number(error?.code) === 1 || Number(error?.status) === 1) {
        continue
      }
      throw error
    }

    for (const record of parseLsofRecords(stdout, port)) {
      const details = await getPosixProcessDetails(record.processId, record.name)
      entries.push({
        ...record,
        ...details
      })
    }
  }

  return entries
}

export async function getListeningEntries(ports) {
  ensureProcessInspectionAvailable()
  const normalizedPorts = ports.map((port) => Number(port)).filter((port) => Number.isInteger(port) && port > 0)
  if (normalizedPorts.length === 0) return []

  return await getPosixListeningEntries(normalizedPorts)
}

async function getPosixProcessEntries() {
  const { stdout } = await execFileAsync('ps', ['-axo', 'pid=,comm=,command='], {
    encoding: 'utf8',
    maxBuffer: 10 * 1024 * 1024
  })

  return String(stdout || '')
    .split(/\r?\n/)
    .map((line) => {
      const match = line.match(/^\s*(\d+)\s+(\S+)\s*(.*)$/)
      if (!match) return null
      const executablePath = match[2] || ''
      const commandLine = (match[3] || executablePath).trim()
      return {
        processId: Number(match[1]),
        name: path.basename(executablePath),
        executablePath,
        commandLine
      }
    })
    .filter(Boolean)
}

export async function getProcessEntries() {
  ensureProcessInspectionAvailable()

  return await getPosixProcessEntries()
}

export async function isProcessRunning(pid) {
  if (!pid) return false

  try {
    process.kill(Number(pid), 0)
    return true
  } catch (error) {
    if (error?.code === 'EPERM') return true
    if (error?.code === 'ESRCH') return false
    return false
  }
}

async function getPosixDescendantPids(parentPid) {
  const { stdout } = await execFileAsync('ps', ['-axo', 'pid=,ppid='], {
    encoding: 'utf8',
    maxBuffer: 1024 * 1024
  })
  const childrenByParent = new Map()

  for (const line of String(stdout || '').split(/\r?\n/)) {
    const match = line.match(/^\s*(\d+)\s+(\d+)\s*$/)
    if (!match) continue
    const pid = Number(match[1])
    const ppid = Number(match[2])
    if (!childrenByParent.has(ppid)) {
      childrenByParent.set(ppid, [])
    }
    childrenByParent.get(ppid).push(pid)
  }

  const descendants = []
  const queue = [...(childrenByParent.get(Number(parentPid)) || [])]
  while (queue.length > 0) {
    const pid = queue.shift()
    descendants.push(pid)
    queue.push(...(childrenByParent.get(pid) || []))
  }

  return descendants
}

function signalProcess(pid, signal) {
  try {
    process.kill(Number(pid), signal)
  } catch (error) {
    if (error?.code !== 'ESRCH') {
      throw error
    }
  }
}

async function killPosixProcessTree(pid) {
  const targetPids = [...(await getPosixDescendantPids(pid)).reverse(), Number(pid)]

  for (const targetPid of targetPids) {
    signalProcess(targetPid, 'SIGTERM')
  }

  await delay(500)

  for (const targetPid of targetPids) {
    if (await isProcessRunning(targetPid)) {
      signalProcess(targetPid, 'SIGKILL')
    }
  }
}

export async function killProcessTree(pid) {
  if (!pid) return

  await killPosixProcessTree(pid)
}
