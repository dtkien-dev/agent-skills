import { expect, test } from 'claude-code/testing'

import { findSecrets, isGuarded, redact } from './lib'

const ROOT = '/repo'
const JWT = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ0ZXN0LXVzZXIifQ.c2lnbmF0dXJlLXZhbHVl'

test('finds conclusive and assignment-shaped secrets, skips placeholders and key lookups', () => {
  const found = findSecrets([
    `headers = {"Authorization": "Bearer ${JWT}"}`,
    'password = "Hunter2-real!"',
    'token = env_var["keycloak_access_token"]',
    'api_key = "<your-api-key>"',
    'headers={"Authorization": f"Bearer {token}"}',
  ].join('\n'))
  expect(found.filter(c => c.kind === 'jwt').length).toBe(1)
  expect(found.some(c => c.kind === 'assignment' && c.line === 2)).toBe(true)
  expect(found.some(c => c.line === 3 || c.line === 4 || c.line === 5)).toBe(false)
  expect(found.every(c => !c.masked.includes('Hunter2-real!'))).toBe(true)
  const pair = findSecrets('db_password = "AbcDef12!"; api_token = "ZyX98765qq"')
  expect(pair.length).toBe(2)
  expect(pair.every(c => !c.masked.includes('AbcDef12!') && !c.masked.includes('ZyX98765qq'))).toBe(true)
})

test('redacts values before they leave the machine', () => {
  const out = redact(`{"access_token": "abcdef123456", "user": "alice"} Bearer ${JWT}`)
  expect(out).not.toContain('abcdef123456')
  expect(out).not.toContain(JWT)
  expect(out).toContain('"user": "alice"')
})

test('guards only test scripts, records and workflow bundles', () => {
  expect(isGuarded('/home/u/git/api-collection/crm/detail.py')).toBe(true)
  expect(isGuarded('/repo/test-runs/2026-10-10-no1-login/T001.spec.ts')).toBe(true)
  expect(isGuarded('/repo/src/app.ts')).toBe(false)
})

function mockWorld(on: any, answers: (questions: Record<string, any>) => Record<string, unknown>, opts: { key?: boolean; logs?: boolean } = {}) {
  on('session.root', async () => ({ value: ROOT }))
  on('env.get', async () => ({ value: opts.key === false ? undefined : 'test-key' }))
  on('settings.read', async () => ({ value: {} }))
  on('fs.exists', async ($: any, e: any) => ({ value: !!opts.logs && e.path === `${ROOT}/.claude/jev-logs.json` }))
  const requests: any[] = []
  on('http.fetch', async ($: any, e: any) => {
    const body = JSON.parse(e.init.body)
    requests.push(body)
    return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ answers: answers(body.questions) }) } }
  })
  const writes: string[] = []
  on('tool.call', { tool: 'Write' }, async ($: any, e: any) => {
    writes.push(e.file_path)
    return { result: { type: 'create', filePath: e.file_path, content: e.content, structuredPatch: [], originalFile: null } }
  })
  return { requests, writes }
}

test('judge_case flags a disagreement and points at triage_logs on failure', async ($, on) => {
  const { requests } = mockWorld(on, () => ({ proof: { score: 0.4 }, verdict: { probabilities: { pass: 0.1, fail: 0.8, inconclusive: 0.1 } } }), { logs: true })
  const answer: any = await $.tool.call({
    tool: 'mcp__jev-test__judge_case',
    case_id: 'T002',
    expected: 'A new customer row with the submitted email',
    observation: 'HTTP 500 {"error":"duplicate key", "token": "zzTopSecret99"}',
    intended_status: 'pass',
  })
  const text = String(answer.result)
  expect(text).toContain('T002: Jev verdict fail (p=0.80)')
  expect(text).toContain('Disagrees with the status you intend to record (pass)')
  expect(text).toContain('mcp__jev-logs__triage_logs')
  expect(JSON.stringify(requests[0].state)).not.toContain('zzTopSecret99')
})

test('judge_case without a key says so and calls nothing', async ($, on) => {
  const { requests } = mockWorld(on, () => ({}), { key: false })
  const answer: any = await $.tool.call({ tool: 'mcp__jev-test__judge_case', expected: 'x', observation: 'y' })
  expect(String(answer.result)).toContain('TYPESAFE_API_KEY is not set')
  expect(requests.length).toBe(0)
})

test('review_scenario lists relevant uncovered dimensions', async ($, on) => {
  mockWorld(on, questions => {
    const out: Record<string, unknown> = {}
    for (const id of Object.keys(questions)) {
      if (id.startsWith('r_')) out[id] = { noul: id === 'r_access' ? 0.2 : 0.9 }
      else out[id] = { score: id === 'c_happy' ? 2.5 : id === 'c_boundary' ? 0.3 : 2 }
    }
    return out
  })
  const answer: any = await $.tool.call({ tool: 'mcp__jev-test__review_scenario', goal: 'Signup form', scenario: 'T001 valid signup' })
  const text = String(answer.result)
  expect(text).toContain('- boundary:')
  expect(text).not.toContain('- access:')
  expect(text).not.toContain('- happy:')
})

test('denies a conclusive secret in a guarded write', async ($, on) => {
  const { writes } = mockWorld(on, () => ({}))
  const answer: any = await $.tool.call({ tool: 'Write', file_path: '/home/u/git/api-collection/crm/detail.py', content: `token = "${JWT}"` })
  expect(answer.isError ?? answer.deny !== undefined).toBe(true)
  expect(writes.length).toBe(0)
})

test('asks Jev about an assignment-shaped value and lets placeholders through', async ($, on) => {
  const { writes, requests } = mockWorld(on, () => ({ s0: { noul: 0.1 } }))
  await $.tool.call({ tool: 'Write', file_path: '/repo/test-runs/run/T001.spec.ts', content: 'const password = "fixture-user-01"' })
  expect(requests.length).toBe(1)
  expect(JSON.stringify(requests[0].state)).not.toContain('fixture-user-01')
  expect(writes.length).toBe(1)
})

test('leaves writes outside guarded folders alone', async ($, on) => {
  const { writes, requests } = mockWorld(on, () => ({}))
  await $.tool.call({ tool: 'Write', file_path: '/repo/src/config.ts', content: `const t = "${JWT}"` })
  expect(writes.length).toBe(1)
  expect(requests.length).toBe(0)
})
