import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptsDir = path.dirname(fileURLToPath(import.meta.url))

export const repoRoot = path.resolve(scriptsDir, '..')
export const defaultApiDir = path.join(repoRoot, 'apps', 'api')
export const defaultAgentDir = path.join(repoRoot, 'apps', 'agent')

export function resolveApiDir(apiDir = defaultApiDir) {
  return path.resolve(apiDir)
}

export function resolveAgentDir(agentDir = defaultAgentDir) {
  return path.resolve(agentDir)
}

function getPythonCandidates(workspaceDir, extraCandidates = []) {
  return [
    path.join(workspaceDir, '.venv', 'Scripts', 'python.exe'),
    path.join(workspaceDir, '.venv', 'bin', 'python'),
    ...extraCandidates,
  ]
}

function formatMissingPythonMessage(workspaceDir, overridePath, envVarName, serviceLabel, fallbackCommands = [], extraCandidates = []) {
  const lines = []

  if (overridePath) {
    lines.push(`${envVarName} points to a missing file: ${overridePath}`)
  } else {
    lines.push(`${serviceLabel} was not found.`)
  }

  lines.push('Checked paths:')
  for (const candidate of getPythonCandidates(workspaceDir, extraCandidates)) {
    lines.push(`- ${candidate}`)
  }
  if (fallbackCommands.length > 0) {
    lines.push(`Fallback commands: ${fallbackCommands.join(', ')}`)
  }
  lines.push(`Set ${envVarName} to override the interpreter path for CI or custom environments.`)

  return lines.join('\n')
}

export function resolveBackendPython(apiDir = defaultApiDir, options = {}) {
  const {
    envVarName = 'API_PYTHON',
    serviceLabel = 'Backend Python interpreter',
    fallbackCommands = [],
    extraCandidates = []
  } = options
  const resolvedApiDir = resolveApiDir(apiDir)
  const overridePath = String(process.env[envVarName] || '').trim()

  if (overridePath) {
    const resolvedOverride = path.resolve(overridePath)
    if (fs.existsSync(resolvedOverride)) {
      return resolvedOverride
    }

    throw new Error(formatMissingPythonMessage(resolvedApiDir, resolvedOverride, envVarName, serviceLabel, fallbackCommands, extraCandidates))
  }

  for (const candidate of getPythonCandidates(resolvedApiDir, extraCandidates)) {
    if (fs.existsSync(candidate)) {
      return candidate
    }
  }

  if (fallbackCommands.length > 0) {
    return fallbackCommands[0]
  }

  throw new Error(formatMissingPythonMessage(resolvedApiDir, '', envVarName, serviceLabel, fallbackCommands, extraCandidates))
}

export function resolveAgentPython(agentDir = defaultAgentDir) {
  const fallbackCommands = process.platform === 'win32' ? ['py'] : ['python3', 'python']
  const extraCandidates = [
    path.join(repoRoot, '.venv', 'Scripts', 'python.exe'),
    path.join(repoRoot, '.venv', 'bin', 'python'),
  ]
  return resolveBackendPython(agentDir, {
    envVarName: 'AGENT_PYTHON',
    serviceLabel: 'Agent Python interpreter',
    fallbackCommands,
    extraCandidates
  })
}

function shellQuote(argument) {
  const value = String(argument)
  const safePattern = process.platform === 'win32'
    ? /^[A-Za-z0-9_./:\\:=-]+$/
    : /^[A-Za-z0-9_./:@%+=,-]+$/

  if (safePattern.test(value)) {
    return value
  }

  if (process.platform === 'win32') {
    return `"${value.replace(/"/g, '""')}"`
  }

  return `'${value.replace(/'/g, `'\\''`)}'`
}

export function buildBackendPythonCommand(args, apiDir = defaultApiDir) {
  return [resolveBackendPython(apiDir), ...args].map(shellQuote).join(' ')
}
