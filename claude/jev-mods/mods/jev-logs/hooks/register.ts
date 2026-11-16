import type { Register } from 'claude-code'

import {
  ago,
  capGroups,
  expandHome,
  formatGroup,
  groupEntries,
  parseConfig,
  parseLog,
  parseLoudness,
  parseProbe,
  type Config,
  type Entry,
  type Group,
  type MediaFacts,
  type Scored,
} from './lib'

const URL = 'https://api.typesafe.ai/v1/systemone'
const TOOL = 'mcp__jev-logs__triage_logs'
const CONFIG = '.claude/jev-logs.json'
const MAX_GROUPS = 200
const BATCH = 20
const STRONG = 1.5
const CHECK_REQUEST = 0.7
const MEDIA = /\.(mp4|mov|m4v|webm|mkv)$/i
const DEFAULT_COMPLAINT = 'Anything that went wrong: errors, failures, retries, timeouts, dropped frames or other anomalies.'

const LEVELS = [
  'Unrelated: routine activity with no bearing on `complaint`.',
  'Context: shows what was running around that time (which story, step, phase), but is not evidence about the problem.',
  'Related: concerns the same component or step as `complaint`, or an anomaly (retry, warning, slow timing) that could contribute to it.',
  'Direct evidence: an error, failure or anomaly that explains or clearly shows the problem in `complaint`.',
]

const CHECK_QUESTION =
  'Is the user telling the coding agent that they have just done something themselves in the running app or environment (ran, recorded, played, exported, uploaded, connected, clicked, restarted) and now want the agent to check the outcome, the logs, or an error that appeared?'

type File = { path: string; name: string; mtimeMs: number }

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

async function readConfig($: any): Promise<Config | undefined> {
  const root = await $.session.root()
  const path = `${root}/${CONFIG}`
  if (!(await $.fs.exists(path))) return undefined
  return parseConfig(String(await $.fs.read(path)))
}

// Files under each source, newest first. A `*` segment matches every directory there.
async function filesUnder($: any, source: string, home: string): Promise<File[]> {
  const parts = expandHome(source, home).split('/')
  let bases = ['']
  for (const [i, part] of parts.entries()) {
    if (i === 0 && part === '') continue
    if (part !== '*') {
      bases = bases.map(b => `${b}/${part}`)
      continue
    }
    const next: string[] = []
    for (const b of bases) {
      const entries = await $.fs.list(b).catch(() => [])
      for (const e of entries) if (e.kind === 'dir') next.push(`${b}/${e.name}`)
    }
    bases = next
  }
  const files: File[] = []
  for (const path of bases) {
    const stat = await $.fs.stat(path).catch(() => undefined)
    if (!stat) continue
    if (stat.kind === 'file') {
      files.push({ path, name: path.split('/').at(-1) ?? path, mtimeMs: stat.mtimeMs })
      continue
    }
    if (stat.kind !== 'dir') continue
    const entries = await $.fs.list(path).catch(() => [])
    for (const e of entries) if (e.kind === 'file' && !e.name.startsWith('.')) files.push({ path: `${path}/${e.name}`, name: e.name, mtimeMs: e.mtimeMs })
  }
  return files.sort((a, b) => b.mtimeMs - a.mtimeMs)
}

async function run($: any, names: string[], args: string[], timeoutMs: number) {
  let lastError: unknown
  for (const name of names) {
    try {
      return await $.process.run([name, ...args], { timeoutMs })
    } catch (error) {
      lastError = error
    }
  }
  throw lastError
}

async function probeMedia($: any, path: string): Promise<MediaFacts | string> {
  try {
    const probe = await run($, ['ffprobe', '/opt/homebrew/bin/ffprobe', '/usr/local/bin/ffprobe'], [
      '-v', 'error', '-show_entries',
      'format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels',
      '-of', 'json', path,
    ], 30_000)
    if (probe.exitCode !== 0) return `ffprobe failed: ${probe.stderr.slice(0, 200)}`
    const facts = parseProbe(probe.stdout)
    if (!facts.hasAudio) return facts
    const loud = await run($, ['ffmpeg', '/opt/homebrew/bin/ffmpeg', '/usr/local/bin/ffmpeg'], [
      '-nostats', '-hide_banner', '-i', path, '-filter_complex', 'ebur128=peak=true', '-f', 'null', '-',
    ], 180_000)
    return { ...facts, ...parseLoudness(loud.stderr) }
  } catch (error) {
    return `could not probe (${error instanceof Error ? error.message : String(error)})`
  }
}

function describeMedia(file: File, facts: MediaFacts | string, now: number): string {
  const head = `Newest export: ${file.path} (${ago(file.mtimeMs, now)})`
  if (typeof facts === 'string') return `${head}\n  ${facts}`
  const parts = [
    facts.video ?? 'NO VIDEO STREAM',
    facts.duration !== undefined ? `${facts.duration.toFixed(2)} s` : undefined,
    facts.audio ?? 'NO AUDIO STREAM',
    facts.loudness !== undefined ? `${facts.loudness} LUFS integrated` : undefined,
    facts.truePeak !== undefined ? `true peak ${facts.truePeak} dBFS` : undefined,
  ].filter(Boolean)
  return `${head}\n  ${parts.join(', ')}`
}

async function scoreGroups($: any, key: string, complaint: string, groups: Group[]): Promise<Scored[]> {
  const batches: Group[][] = []
  for (let i = 0; i < groups.length; i += BATCH) batches.push(groups.slice(i, i + BATCH))
  const scores = await Promise.all(
    batches.map(async batch => {
      const questions: Record<string, unknown> = {}
      batch.forEach((_, i) => {
        questions[`l${i}`] = {
          type: 'score',
          instructions: `A developer is triaging app logs after the user reported \`complaint\`. How useful is the log entry \`entries[${i}]\` (its message, how many times it repeated, first and last time) for understanding that problem?`,
          criteria: LEVELS,
        }
      })
      const state = {
        complaint,
        entries: batch.map(g => ({ message: g.text, level: g.level, repeats: g.repeats, first: g.first, last: g.last })),
      }
      const answers = await jev($, key, state, questions)
      return batch.map((_, i) => Number(answers[`l${i}`]?.score ?? 0))
    }),
  )
  const flat = scores.flat()
  return groups.map((g, i) => ({ ...g, score: flat[i] }))
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const config = await readConfig($).catch(() => undefined)
    if (config) {
      await $.tool.register({
        name: 'triage_logs',
        isDeferred: false,
        description:
          "Check what happened after the user tried something in the app (recorded, played, exported, uploaded...). Reads this project's newest log files (sources in .claude/jev-logs.json), folds repeated lines, has the Jev model rank every entry by relevance to `complaint`, and probes the newest exported video (streams, duration, loudness). Call this first, before reading log files by hand; then open only what it points to.",
        inputSchema: {
          type: 'object',
          properties: {
            complaint: {
              type: 'string',
              description:
                "What to look for: the symptom the user reported (their words are fine, any language), or the behaviour you just changed and need to verify. Leave out to look for anything that went wrong.",
            },
            paths: { type: 'array', items: { type: 'string' }, description: 'Extra log files to include (e.g. a dev server output file you wrote).' },
            since_minutes: { type: 'number', description: 'Only logs modified in this window, besides the newest (default 120).' },
            limit: { type: 'number', description: 'How many entries to return (default 12, max 30).' },
          },
        },
      })
    }
    return next(e)
  })

  on('tool.call', { tool: TOOL }, async ($, e: any) => {
    const started = Date.now()
    const config = await readConfig($).catch(() => undefined)
    if (!config) return { result: `No ${CONFIG} in this project; nothing to read.` }
    const complaint = typeof e.complaint === 'string' && e.complaint.trim() ? e.complaint.trim() : DEFAULT_COMPLAINT
    const limit = Math.min(Math.max(Number(e.limit) || 12, 1), 30)
    const windowMs = (Number(e.since_minutes) > 0 ? Number(e.since_minutes) : 120) * 60_000
    const home = (await $.env.get('HOME')) ?? ''
    const now = Date.now()

    const logFiles = (await Promise.all(config.logs.map(s => filesUnder($, s, home)))).flat().sort((a, b) => b.mtimeMs - a.mtimeMs)
    const chosen = logFiles.filter((f, i) => i === 0 || now - f.mtimeMs <= windowMs).slice(0, config.maxFiles)
    for (const p of Array.isArray(e.paths) ? e.paths : []) {
      const extra = await filesUnder($, String(p), home)
      if (extra[0]) chosen.push(extra[0])
    }

    const out: string[] = []
    const media = (await Promise.all(config.media.map(s => filesUnder($, s, home)))).flat().filter(f => MEDIA.test(f.name)).sort((a, b) => b.mtimeMs - a.mtimeMs)[0]
    if (media && now - media.mtimeMs <= windowMs) out.push(describeMedia(media, await probeMedia($, media.path), now))
    else if (config.media.length) out.push(`No exported video in the last ${Math.round(windowMs / 60_000)} min.`)

    if (chosen.length === 0) return { result: [...out, 'No log files found under the configured sources.'].join('\n') }
    const entries: Entry[] = []
    for (const f of chosen) {
      const text = await $.fs.read(f.path).catch(() => '')
      entries.push(...parseLog(f.name, String(text)))
    }
    const all = groupEntries(entries)
    const groups = capGroups(all, MAX_GROUPS)
    const files = `Files: ${chosen.map(f => `${f.name} (${ago(f.mtimeMs, now)})`).join(', ')}`
    const summary = `${entries.length} lines folded into ${all.length} distinct entries${all.length > groups.length ? ` (${groups.length} ranked: all errors/warnings, then the newest)` : ''}.`
    const errors = all.filter(g => g.level === 'ERROR')

    const key = await apiKey($)
    const fallback = (why: string) => {
      const loud = all.filter(g => g.level === 'ERROR' || g.level === 'WARN').slice(-limit)
      return [...out, files, summary, `${why}; errors and warnings only:`, ...loud.map(g => formatGroup(g, false))].join('\n')
    }
    if (!key) return { result: fallback('TYPESAFE_API_KEY is not set') }

    try {
      const scored = (await scoreGroups($, key, complaint, groups)).sort((a, b) => b.score - a.score || b.last.localeCompare(a.last))
      const strong = scored.filter(g => g.score >= STRONG)
      const shown = (strong.length ? strong : scored).slice(0, strong.length ? limit : Math.min(limit, 5))
      const missed = errors.filter(g => !shown.some(s => s.key === g.key))
      const ms = Date.now() - started
      $.ui.log(`jev-logs: ${all.length} entries ranked in ${ms} ms`)
      const head = strong.length
        ? `Most relevant to "${complaint}" (Jev score 0-3, ranked in ${ms} ms):`
        : `Nothing scored as clearly relevant to "${complaint}" (all below ${STRONG}/3); best guesses:`
      return {
        result: [
          ...out,
          files,
          summary,
          head,
          ...shown.map(g => formatGroup(g, true)),
          ...(missed.length ? ['Other errors (ranked lower):', ...missed.slice(0, 10).map(g => formatGroup(g, false))] : []),
        ].join('\n'),
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      $.ui.log(`jev-logs: Jev failed (${message})`)
      return { result: fallback(`Jev ranking failed (${message})`) }
    }
  })

  // Nudges the agent to the tool when the user reports they just tried something.
  on('prompt.submit', async ($, e, next) => {
    const text = e.text.trim()
    const typed = e.origin.kind === 'composer' || e.origin.kind === 'bridge'
    if (!typed || text.length < 6 || text.startsWith('/')) return next(e)
    try {
      if (!(await readConfig($))) return next(e)
      const key = await apiKey($)
      if (!key) return next(e)
      const answers = await jev($, key, { prompt: text }, { check: { type: 'noul', instructions: CHECK_QUESTION } })
      const p = Number(answers.check?.noul ?? 0)
      if (p < CHECK_REQUEST) return next(e)
      $.ui.log(`jev-logs: check request (p=${p.toFixed(2)}), pointed the agent at triage_logs`)
      const hint = `jev-logs (Jev, p=${p.toFixed(2)}): the user just tried something in the app and wants the result checked. Call ${TOOL} first, with \`complaint\` set to the symptom they reported or the behaviour you need to verify, and read logs by hand only where it points.`
      return next({ ...e, context: [...(e.context ?? []), hint] })
    } catch (error) {
      $.ui.log(`jev-logs: prompt check skipped (${error instanceof Error ? error.message : String(error)})`)
      return next(e)
    }
  })
}
