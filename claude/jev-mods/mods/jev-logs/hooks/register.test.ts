import { expect, test } from 'claude-code/testing'

import { groupEntries, parseLog, parseLoudness } from './lib'

const ROOT = '/repo'
const LOGS = '/home/logs'
const NOW = Date.now()

const TEXT_LOG = [
  '2026-10-08T14:11:35.302Z INFO storycapture::frontend source="electron-host" start_author_preview stream_id="author-ef4e1aa7-e790-4e2f-a819-e9c5bd3da051"',
  '2026-10-08T14:47:12.433Z WARN storycapture::frontend automation_target_recovery verb="wait-for-visible" reason="not_found" attempt="9" elapsed_ms="12637"',
  '2026-10-08T14:47:13.985Z WARN storycapture::frontend automation_target_recovery verb="wait-for-visible" reason="not_found" attempt="10" elapsed_ms="14234"',
  '2026-10-08T14:47:15.554Z WARN storycapture::frontend automation_target_recovery verb="wait-for-visible" reason="not_found" attempt="11" elapsed_ms="15786"',
].join('\n')
const JSONL = [
  '{"schema_version":2,"emitted_at":"2026-10-08T14:12:06.000Z","level":"error","event":"recording.target.failed","details":{"verb":"hover","elapsed_ms":30016}}',
  '{"schema_version":2,"emitted_at":"2026-10-08T14:12:08.000Z","level":"info","event":"recording.terminal","details":{"outcome":"completed"}}',
].join('\n')

test('folds repeats that differ only in numbers and ids', () => {
  const groups = groupEntries(parseLog('a.log', TEXT_LOG))
  expect(groups.length).toBe(2)
  const warn = groups.find(g => g.level === 'WARN')!
  expect(warn.repeats).toBe(3)
  expect(warn.first).toBe('2026-10-08T14:47:12.433Z')
  expect(warn.last).toBe('2026-10-08T14:47:15.554Z')
})

test('flattens JSON lines to level, event and details', () => {
  const [first] = parseLog('b.jsonl', JSONL)
  expect(first.level).toBe('ERROR')
  expect(first.ts).toBe('2026-10-08T14:12:06.000Z')
  expect(first.text).toBe('ERROR recording.target.failed {"verb":"hover","elapsed_ms":30016}')
})

test('reads the final ebur128 summary', () => {
  const stderr = '[Parsed_ebur128_0] t: 1 I: -30.0 LUFS\n  Integrated loudness:\n    I:         -14.4 LUFS\n  True peak:\n    Peak:       -1.2 dBFS'
  expect(parseLoudness(stderr)).toEqual({ loudness: -14.4, truePeak: -1.2 })
})

function mockWorld(on: any, scores: (entries: any[]) => number[] | null, noul = 0.95) {
  on('session.root', async () => ({ value: ROOT }))
  on('env.get', async ($: any, e: any) => ({ value: e.name === 'HOME' ? '/home' : 'test-key' }))
  on('settings.read', async () => ({ value: {} }))
  on('fs.exists', async ($: any, e: any) => ({ value: e.path === `${ROOT}/.claude/jev-logs.json` }))
  on('fs.read', async ($: any, e: any) => {
    if (e.path.endsWith('jev-logs.json')) return { value: JSON.stringify({ logs: ['~/logs'], maxFiles: 4 }) }
    if (e.path.endsWith('a.log')) return { value: TEXT_LOG }
    if (e.path.endsWith('b.jsonl')) return { value: JSONL }
    return { deny: `unexpected read ${e.path}` }
  })
  on('fs.stat', async ($: any, e: any) => ({ value: { kind: e.path === LOGS ? 'dir' : 'file', size: 1, mtimeMs: NOW, isLink: false } }))
  on('fs.list', async () => ({ value: [
    { name: 'a.log', kind: 'file', size: 1, mtimeMs: NOW - 60_000, isLink: false },
    { name: 'b.jsonl', kind: 'file', size: 1, mtimeMs: NOW - 120_000, isLink: false },
    { name: 'old.log', kind: 'file', size: 1, mtimeMs: NOW - 86_400_000, isLink: false },
  ] }))
  const requests: any[] = []
  on('http.fetch', async ($: any, e: any) => {
    const body = JSON.parse(e.init.body)
    requests.push(body)
    const answers: Record<string, unknown> = {}
    if (body.questions.check) answers.check = { type: 'noul', noul }
    else {
      const ranked = scores(body.state.entries)
      if (!ranked) return { value: { status: 503, ok: false, headers: {}, text: 'unavailable' } }
      ranked.forEach((s, i) => (answers[`l${i}`] = { type: 'score', score: s }))
    }
    return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ answers }) } }
  })
  return requests
}

test('ranks folded entries against the complaint and keeps errors visible', async ($, on) => {
  const requests = mockWorld(on, entries => entries.map((e: any) => (e.message.includes('wait-for-visible') ? 2.7 : e.level === 'ERROR' ? 0.4 : 0.2)))
  const answer: any = await $.tool.call({ tool: 'mcp__jev-logs__triage_logs', complaint: 'story đứng ở một bước rồi fail' })
  const text = String(answer.result)
  expect(requests[0].state.complaint).toBe('story đứng ở một bước rồi fail')
  expect(text).toContain('Files: a.log (1 min ago), b.jsonl (2 min ago)')
  expect(text).not.toContain('old.log')
  expect(text).toContain('2.70 14:47:12→14:47:15 ×3')
  expect(text).toContain('Other errors (ranked lower):')
  expect(text).toContain('recording.target.failed')
})

test('falls back to errors and warnings when Jev fails', async ($, on) => {
  mockWorld(on, () => null)
  const answer: any = await $.tool.call({ tool: 'mcp__jev-logs__triage_logs' })
  expect(String(answer.result)).toContain('errors and warnings only:')
  expect(String(answer.result)).toContain('recording.target.failed')
})
