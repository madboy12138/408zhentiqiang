import { spawnSync } from 'node:child_process'

import { resolveApiDir, resolveBackendPython } from './backend-python.mjs'

const apiDir = resolveApiDir()
const python = resolveBackendPython(apiDir)

const steps = [
  {
    label: 'backend boundary check',
    args: ['scripts/check_backend_boundaries.py'],
  },
  {
    label: 'backend pytest',
    args: ['-m', 'pytest', 'tests', '-q'],
  },
  {
    label: 'backend compileall',
    args: ['-m', 'compileall', 'app'],
  },
]

for (const step of steps) {
  console.log(`\n> ${step.label}`)
  const result = spawnSync(python, step.args, {
    cwd: apiDir,
    env: process.env,
    stdio: 'inherit',
  })

  if (result.error) {
    throw result.error
  }

  if (result.status !== 0) {
    process.exit(result.status ?? 1)
  }
}
