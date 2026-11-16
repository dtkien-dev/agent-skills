import type { Register } from 'claude-code'

import { clip, DIMENSIONS, findSecrets, isGuarded, redact, type Candidate } from './lib'

const URL = 'https://api.typesafe.ai/v1/systemone'
const SKILL = 'interactive-test'
const JUDGE = 'mcp__jev-test__judge_case'
const REVIEW = 'mcp__jev-test__review_scenario'
const TRIAGE = 'mcp__jev-logs__triage_logs'
const LOGS_CONFIG = '.claude/jev-logs.json'
const MAX_TEXT = 8000
const LEAK = 0.6
const RELEVANT = 0.6
const COVERED = 1.5

const PROOF = [
  'Contradicts: the observation shows the expected outcome did not happen.',
  'No proof: the observation is only indirect (an HTTP status, a navigation, a click that ran) and says nothing about the expected outcome itself.',
  'Partial: the observation shows part of the expected outcome, or shows it without the detail that tells success from failure.',
  'Proves it: the observation directly shows the expected outcome, including the detail that tells success from failure.',
]

const COVERAGE = [
  'Missing: no case in `scenario` exercises this.',
  'Weak: a case touches it in passing, without its own expected outcome.',
  'Covered: at least one case targets it with a concrete expected outcome.',
  'Thorough: several cases target it, including its edge cases.',
]

const LEAK_QUESTION =
  'A coding agent is about to write the line in `line` into `file`, a test script or test record. The candidate value was replaced by its shape. Is it a hardcoded real credential (password, token, API key) rather than a placeholder, a sample or fixture value, a key name, or a reference read at runtime?'

const ADDON = `

## Jev add-on (jev-test mod)

This session runs the jev-test mod. Its tools are deferred: load \`${REVIEW}\` and \`${JUDGE}\` by exact name before first use. They only score text; you still design, run and judge every case yourself.

- Before presenting a scenario for approval, call \`${REVIEW}\` with the goal and the drafted cases. Treat its gaps as suggestions: offer the relevant ones to the user as extra cases; never add or run a case without the normal approval.
- After executing a case and before recording its status, call \`${JUDGE}\` with the case's expected outcome, the concrete observation, and the status you intend to record. Its verdict is advisory: the recorded status comes from your evidence. When it disagrees, re-check the evidence before recording; when it reports a failure and offers \`${TRIAGE}\`, use it to look for the cause.
- Never put secret values in these tool inputs; the mod redacts obvious credentials, then sends the rest to the Jev API.
- Writes under \`test-runs/\`, \`api-collection/\`, \`plans/\` and \`discussion/\` are screened for hardcoded credentials. A denied write means: remove the literal and read it from the secret source the skill names.
`

async function apiKey($: any): Promise<string | undefined> {
  const fromEnv = await $.env.get('TYPESAFE_API_KEY')
  if (fromEnv) return fromEnv
  const env = (await $.settings.read())['env'] as Record<string, unknown> | undefined
  const value = env?.['TYPESAFE_API_KEY']
  return typeof value === 'string' && value ? value : undefined
}

async function jev($: any, key: string, state: unknown, questions: Record<string, unknown>): Promise<any> {
  const response = await $.http.fetch(URL, {
    method: 'POST',
    headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
    body: JSON.stringify({ model: 'jev-latest', state, questions }),
  })
  if (!response.ok) throw new Error(`Jev ${response.status}: ${String(response.text).slice(0, 120)}`)
  return JSON.parse(response.text).answers
}

const errorText = (error: unknown) => (error instanceof Error ? error.message : String(error))
const text = (value: unknown) => (typeof value === 'string' ? value.trim() : '')

async function hasLogsConfig($: any): Promise<boolean> {
  const root = await $.session.root()
  return $.fs.exists(`${root}/${LOGS_CONFIG}`).catch(() => false)
}

async function judgeCase($: any, e: any): Promise<string> {
  const id = text(e.case_id) || 'case'
  const expected = text(e.expected)
  const observation = text(e.observation)
  const intended = text(e.intended_status).toLowerCase()
  if (!expected || !observation) return '`expected` and `observation` are both required.'
  const key = await apiKey($)
  if (!key) return `${id}: TYPESAFE_API_KEY is not set, so there is no Jev judgment. Judge the case from your evidence as the skill says.`

  const state = {
    case_id: id,
    type: text(e.type) || 'unspecified',
    steps: clip(redact(text(e.steps)), 2000),
    expected: clip(redact(expected), 2000),
    observation: clip(redact(observation), MAX_TEXT),
  }
  const answers = await jev($, key, state, {
    proof: {
      type: 'score',
      instructions: 'A tester ran the case in `steps` and recorded `observation`. How strongly does `observation` show that `expected` happened?',
      criteria: PROOF,
    },
    verdict: {
      type: 'choice',
      instructions: 'Given only `expected` and `observation`, what status should the tester record for this case? For a negative case, the expected rejection observed is a pass.',
      criteria: {
        pass: 'The observation shows the expected outcome.',
        fail: 'The observation shows behavior that differs from the expected outcome.',
        inconclusive: 'The observation cannot tell whether the expected outcome happened; more evidence is needed.',
      },
    },
  })
  const proof = Number(answers.proof?.score ?? 0)
  const probabilities = (answers.verdict?.probabilities ?? {}) as Record<string, number>
  const [verdict, p] = Object.entries(probabilities).sort((a, b) => b[1] - a[1])[0] ?? ['inconclusive', 0]

  const lines = [`${id}: Jev verdict ${verdict} (p=${p.toFixed(2)}), proof ${proof.toFixed(2)}/3.`]
  if (intended && intended !== verdict) {
    lines.push(`Disagrees with the status you intend to record (${intended}): re-check the evidence before recording it.`)
  }
  if (verdict === 'inconclusive' || proof < COVERED) {
    lines.push('The observation is weak evidence: capture the detail that tells success from failure (persisted value, rendered text, response field), not only a status or a navigation.')
  }
  if (verdict === 'fail' && (await hasLogsConfig($))) {
    lines.push(`To look for the cause, call ${TRIAGE} with complaint "${id}: expected ${clip(expected, 160)}; observed ${clip(observation, 160)}".`)
  }
  lines.push('Advisory only: record the status from your own evidence.')
  return lines.join('\n')
}

async function reviewScenario($: any, e: any): Promise<string> {
  const goal = text(e.goal)
  const scenario = text(e.scenario)
  if (!goal || !scenario) return '`goal` and `scenario` are both required.'
  const key = await apiKey($)
  if (!key) return 'TYPESAFE_API_KEY is not set, so there is no Jev coverage review. Review the scenario yourself as the skill says.'

  const questions: Record<string, unknown> = {}
  for (const [name, description] of Object.entries(DIMENSIONS)) {
    questions[`r_${name}`] = {
      type: 'noul',
      instructions: `Does testing ${description} matter for the feature in \`goal\`, in its target environment?`,
    }
    questions[`c_${name}`] = {
      type: 'score',
      instructions: `How well do the cases in \`scenario\` cover ${description}?`,
      criteria: COVERAGE,
    }
  }
  const answers = await jev($, key, { goal: clip(redact(goal), 2000), scenario: clip(redact(scenario), MAX_TEXT) }, questions)
  const rows = Object.entries(DIMENSIONS).map(([name, description]) => ({
    name,
    description,
    relevance: Number(answers[`r_${name}`]?.noul ?? 0),
    coverage: Number(answers[`c_${name}`]?.score ?? 0),
  }))
  const gaps = rows.filter(r => r.relevance >= RELEVANT && r.coverage < COVERED).sort((a, b) => a.coverage - b.coverage)
  const covered = rows.filter(r => !gaps.includes(r)).map(r => `${r.name} ${r.coverage.toFixed(1)}`)
  return [
    gaps.length ? 'Likely gaps (Jev: relevance p, coverage 0-3):' : 'No clear coverage gaps.',
    ...gaps.map(g => `- ${g.name}: ${g.description} (p=${g.relevance.toFixed(2)}, coverage ${g.coverage.toFixed(1)})`),
    `Other dimensions: ${covered.join(', ')}.`,
    'Suggestions only: offer relevant gaps to the user as extra cases; add none without approval.',
  ].join('\n')
}

// Conclusive patterns deny outright; an assignment-shaped one asks Jev when it can.
async function screenWrite($: any, path: string, content: string): Promise<{ deny?: string; warn?: string }> {
  if (!isGuarded(path)) return {}
  const found = findSecrets(content)
  if (!found.length) return {}
  const certain = found.filter(c => c.isCertain)
  const describe = (cs: Candidate[]) => cs.slice(0, 5).map(c => `line ${c.line} (${c.kind}): ${c.masked}`).join('; ')
  const reason = (cs: Candidate[]) =>
    `jev-test: ${path} would hold a hardcoded credential: ${describe(cs)}. Read it at runtime from the secret source instead (interactive-test secret handling).`
  if (certain.length) return { deny: reason(certain) }

  const key = await apiKey($)
  if (!key) return { warn: `jev-test: possible hardcoded credential in ${path}: ${describe(found)}. Make sure these are not real secrets.` }
  const questions: Record<string, unknown> = {}
  found.slice(0, 10).forEach((_, i) => (questions[`s${i}`] = { type: 'noul', instructions: LEAK_QUESTION.replace('`line`', `\`lines[${i}]\``) }))
  const answers = await jev($, key, { file: path, lines: found.slice(0, 10).map(c => c.masked) }, questions)
  const leaks = found.slice(0, 10).filter((_, i) => Number(answers[`s${i}`]?.noul ?? 0) >= LEAK)
  return leaks.length ? { deny: reason(leaks) } : {}
}

// Runs the write unless the screen denies it; a warning reaches the model after the result.
async function screened($: any, e: any, next: any, path: string, content: string) {
  const screen: { deny?: string; warn?: string } = await screenWrite($, path, content).catch(error => ({ warn: `jev-test: secret screen skipped (${errorText(error)})` }))
  if (screen.deny) return { deny: screen.deny }
  const ran = await next(e)
  return screen.warn && ran.deny === undefined ? { ...ran, context: [...(ran.context ?? []), screen.warn] } : ran
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.tool.register({
      name: 'judge_case',
      isDeferred: true,
      description:
        "interactive-test helper: has the Jev model judge whether a case's observation proves its expected outcome (proof 0-3, verdict pass/fail/inconclusive). Advisory second opinion; you still record the status from your evidence.",
      inputSchema: {
        type: 'object',
        properties: {
          case_id: { type: 'string', description: 'Stable case ID, e.g. T001.' },
          type: { type: 'string', description: 'UI, API, database, performance or security.' },
          steps: { type: 'string', description: 'What was done, briefly.' },
          expected: { type: 'string', description: 'The expected outcome as agreed before execution.' },
          observation: { type: 'string', description: 'What was actually observed: snapshot excerpt, rendered text, response body, rows. No secret values.' },
          intended_status: { type: 'string', enum: ['pass', 'fail', 'blocked', 'skipped'], description: 'The status you intend to record.' },
        },
        required: ['expected', 'observation'],
      },
    })
    await $.tool.register({
      name: 'review_scenario',
      isDeferred: true,
      description:
        'interactive-test helper: has the Jev model score how a drafted test scenario covers the usual dimensions (happy path, validation, boundary, access, errors, repeats, persistence) and lists likely gaps. Suggestions only.',
      inputSchema: {
        type: 'object',
        properties: {
          goal: { type: 'string', description: 'The feature or behavior under test and its pass/fail criteria.' },
          scenario: { type: 'string', description: 'The drafted cases: IDs, steps, expected outcomes. No secret values.' },
        },
        required: ['goal', 'scenario'],
      },
    })
    return next(e)
  })

  on('tool.call', { tool: JUDGE }, async ($, e: any) => {
    try {
      return { result: await judgeCase($, e) }
    } catch (error) {
      $.ui.log(`jev-test: judge failed (${errorText(error)})`)
      return { result: `Jev judgment failed (${errorText(error)}). Judge the case from your evidence as the skill says.` }
    }
  })

  on('tool.call', { tool: REVIEW }, async ($, e: any) => {
    try {
      return { result: await reviewScenario($, e) }
    } catch (error) {
      $.ui.log(`jev-test: review failed (${errorText(error)})`)
      return { result: `Jev coverage review failed (${errorText(error)}). Review the scenario yourself as the skill says.` }
    }
  })

  on('tool.call', { tool: 'Write' }, ($, e, next) => screened($, e, next, e.file_path, e.content))
  on('tool.call', { tool: 'Edit' }, ($, e, next) => screened($, e, next, e.file_path, e.new_string))

  // Only when interactive-test loads: the skill itself stays unchanged without this mod.
  on('skill.prompt', { skill: SKILL }, async ($, e, next) => {
    const expanded = await next(e)
    return { text: expanded.text + ADDON }
  })
}
