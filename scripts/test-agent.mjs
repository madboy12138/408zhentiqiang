import { spawnSync } from 'node:child_process'

import { resolveAgentDir, resolveAgentPython } from './backend-python.mjs'

const agentDir = resolveAgentDir()
const python = resolveAgentPython(agentDir)

const steps = [
  {
    label: 'agent pytest',
    args: ['-m', 'pytest', 'tests', '-q'],
  },
  {
    label: 'agent compileall',
    args: ['-m', 'compileall', 'app'],
  },
]

for (const step of steps) {
  console.log(`\n> ${step.label}`)
  const result = spawnSync(python, step.args, {
    cwd: agentDir,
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
