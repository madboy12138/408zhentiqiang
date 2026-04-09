import fs from 'node:fs'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptsDir = path.dirname(fileURLToPath(import.meta.url))

export const repoRoot = path.resolve(scriptsDir, '..')
export const defaultApiDir = path.join(repoRoot, 'apps', 'api')

export function resolveApiDir(apiDir = defaultApiDir) {
  return path.resolve(apiDir)
}

function getPythonCandidates(apiDir) {
  return [
    path.join(apiDir, '.venv', 'Scripts', 'python.exe'),
    path.join(apiDir, '.venv', 'bin', 'python'),
  ]
}

function formatMissingPythonMessage(apiDir, overridePath) {
  const lines = []

  if (overridePath) {
    lines.push(`API_PYTHON points to a missing file: ${overridePath}`)
  } else {
    lines.push('Backend Python interpreter was not found.')
  }

  lines.push('Checked paths:')
  for (const candidate of getPythonCandidates(apiDir)) {
    lines.push(`- ${candidate}`)
  }
  lines.push('Set API_PYTHON to override the interpreter path for CI or custom environments.')

  return lines.join('\n')
}

export function resolveBackendPython(apiDir = defaultApiDir) {
  const resolvedApiDir = resolveApiDir(apiDir)
  const overridePath = process.env.API_PYTHON?.trim()

  if (overridePath) {
    const resolvedOverride = path.resolve(overridePath)
    if (fs.existsSync(resolvedOverride)) {
      return resolvedOverride
    }

    throw new Error(formatMissingPythonMessage(resolvedApiDir, resolvedOverride))
  }

  for (const candidate of getPythonCandidates(resolvedApiDir)) {
    if (fs.existsSync(candidate)) {
      return candidate
    }
  }

  throw new Error(formatMissingPythonMessage(resolvedApiDir))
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
