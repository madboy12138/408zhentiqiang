import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import path from 'node:path'

import { repoRoot, resolveAgentDir, resolveAgentPython } from './backend-python.mjs'

const agentDir = resolveAgentDir()
const python = resolveAgentPython(agentDir)
const args = new Set(process.argv.slice(2))
const withPlaywright = args.has('--with-playwright')
const reportDir = path.join(repoRoot, 'docs', 'kaoyan-agent', 'implementation', 'reports', 'phase9')

function run(label, command, commandArgs, options = {}) {
  console.log(`\n> ${label}`)
  const result = spawnSync(command, commandArgs, {
    cwd: options.cwd || repoRoot,
    env: options.env || process.env,
    stdio: 'inherit',
    shell: false,
  })
  if (result.error) {
    throw result.error
  }
  if (result.status !== 0) {
    process.exit(result.status ?? 1)
  }
}

fs.mkdirSync(reportDir, { recursive: true })

run('agent generator eval', python, [
  '-m',
  'pytest',
  '-q',
  'tests/test_plan_generator_eval.py',
  'tests/test_question_generator_eval.py',
  'tests/test_summary_generator_eval.py',
  'tests/test_explanation_generator_eval.py',
  'tests/test_wrong_book_generator_eval.py',
  'tests/test_retrospective_generator_eval.py',
  'tests/test_self_assessment_generator_eval.py',
], { cwd: agentDir })

run('agent dialogue eval metadata', python, [
  '-m',
  'pytest',
  '-q',
  '-o',
  'addopts=',
  '-m',
  'dialogue_eval',
  'tests/test_phase6_dialogue_eval.py',
], { cwd: agentDir })

run('agent eval summary report', python, [
  'scripts/phase9_eval_summary.py',
  '--output',
  'docs/kaoyan-agent/implementation/reports/phase9/9a_eval_summary.json',
], { cwd: agentDir })

run('agent deterministic LangGraph 50-user load', python, [
  'scripts/phase9_langgraph_load.py',
  '--users',
  '50',
  '--output',
  'docs/kaoyan-agent/implementation/reports/phase9/9a_langgraph_load.json',
], { cwd: agentDir })

if (withPlaywright) {
  if (process.platform === 'win32') {
    run('web Playwright E2E', 'cmd.exe', ['/d', '/s', '/c', 'npm --workspace apps/web run test:e2e'])
  } else {
    run('web Playwright E2E', 'npm', ['--workspace', 'apps/web', 'run', 'test:e2e'])
  }
} else {
  console.log('\n> web Playwright E2E')
  console.log('Skipped by default. Run `node scripts/phase9-agent-9a.mjs --with-playwright` to include it.')
}
