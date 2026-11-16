// Pure helpers for jev-logs: parsing log files into entries, folding repeats
// into groups, reading ffprobe/ffmpeg output and formatting the answer.

export type Config = { logs: string[]; media: string[]; maxFiles: number }
export type Entry = { ts: string; level: string; text: string; file: string }
export type Group = Entry & { key: string; first: string; last: string; repeats: number }
export type Scored = Group & { score: number }

export const LINES_PER_FILE = 4000
const TEXT_CHARS = 400
const KEY_CHARS = 200
const JSON_META = new Set(['schema_version', 'redaction_version', 'process_sequence', 'session_sequence'])

export function parseConfig(raw: string): Config {
  const data = JSON.parse(raw) as Record<string, unknown>
  const list = (v: unknown) => (Array.isArray(v) ? v.filter((x): x is string => typeof x === 'string' && x.trim() !== '') : [])
  const maxFiles = Number(data.maxFiles)
  return { logs: list(data.logs), media: list(data.media), maxFiles: maxFiles > 0 ? Math.min(maxFiles, 12) : 4 }
}

export function expandHome(path: string, home: string): string {
  return path === '~' ? home : path.startsWith('~/') ? `${home}${path.slice(1)}` : path
}

const LEVEL = /\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL|PANIC)\b/i
const LEADING_TS = /^\[?(\d{4}-\d{2}-\d{2}[T ][\d:.]+(?:Z|[+-]\d{2}:?\d{2})?)\]?\s*/

function fromJson(obj: Record<string, unknown>): { ts: string; level: string; text: string } {
  const pick = (...keys: string[]) => {
    for (const k of keys) if (obj[k] !== undefined && obj[k] !== null) return { k, v: String(obj[k]) }
    return undefined
  }
  const ts = pick('emitted_at', 'timestamp', 'time', 'ts', '@timestamp')
  const level = pick('level', 'severity', 'lvl')
  const msg = pick('event', 'msg', 'message')
  const used = new Set([ts?.k, level?.k, msg?.k])
  const rest: Record<string, unknown> = {}
  for (const [k, v] of Object.entries(obj)) if (!used.has(k) && !JSON_META.has(k)) rest[k] = v
  const body = 'details' in rest && Object.keys(rest).length <= 4 ? rest.details : rest
  const lvl = normLevel(level?.v ?? '')
  return { ts: ts?.v ?? '', level: lvl, text: `${lvl} ${msg?.v ?? ''} ${JSON.stringify(body)}`.trim() }
}

// One entry per non-empty line; JSON lines are flattened to "event {details}".
export function parseLog(file: string, text: string): Entry[] {
  const lines = text.split('\n').slice(-LINES_PER_FILE)
  const entries: Entry[] = []
  for (const raw of lines) {
    const line = raw.trim()
    if (!line) continue
    if (line.startsWith('{')) {
      try {
        const parsed = fromJson(JSON.parse(line))
        entries.push({ ...parsed, text: parsed.text.slice(0, TEXT_CHARS), file })
        continue
      } catch {
        // not JSON after all; read it as text
      }
    }
    const m = line.match(LEADING_TS)
    const rest = m ? line.slice(m[0].length) : line
    const level = rest.match(LEVEL)?.[1] ?? ''
    entries.push({ ts: m?.[1] ?? '', level: normLevel(level), text: rest.slice(0, TEXT_CHARS), file })
  }
  return entries
}

function normLevel(level: string): string {
  const l = level.toUpperCase()
  return l === 'WARNING' ? 'WARN' : l === 'FATAL' || l === 'PANIC' ? 'ERROR' : l
}

// Ids, hashes and numbers vary between repeats of the same message.
export function groupKey(text: string): string {
  return text
    .replace(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi, '<id>')
    .replace(/\b[0-9a-f]{12,}\b/gi, '<hex>')
    .replace(/\d+(\.\d+)?/g, '#')
    .slice(0, KEY_CHARS)
}

export function groupEntries(entries: Entry[]): Group[] {
  const groups = new Map<string, Group>()
  for (const e of entries) {
    const key = `${e.level}|${groupKey(e.text)}`
    const g = groups.get(key)
    if (g) {
      g.repeats++
      if (e.ts) g.last = e.ts
    } else {
      groups.set(key, { ...e, key, first: e.ts, last: e.ts, repeats: 1 })
    }
  }
  return [...groups.values()]
}

// Keeps every error and warning group, then the most recent of the rest.
export function capGroups(groups: Group[], max: number): Group[] {
  if (groups.length <= max) return groups
  const loud = groups.filter(g => g.level === 'ERROR' || g.level === 'WARN')
  const quiet = groups.filter(g => g.level !== 'ERROR' && g.level !== 'WARN').sort((a, b) => b.last.localeCompare(a.last))
  return [...loud.slice(0, max), ...quiet].slice(0, max)
}

export type MediaFacts = {
  duration?: number
  video?: string
  audio?: string
  hasAudio: boolean
  loudness?: number
  truePeak?: number
}

export function parseProbe(json: string): MediaFacts {
  const data = JSON.parse(json) as { format?: { duration?: string }; streams?: Record<string, unknown>[] }
  const streams = data.streams ?? []
  const v = streams.find(s => s.codec_type === 'video')
  const a = streams.find(s => s.codec_type === 'audio')
  const fps = (rate: unknown) => {
    const [n, d] = String(rate ?? '').split('/').map(Number)
    return n && d ? Math.round((n / d) * 100) / 100 : undefined
  }
  return {
    duration: data.format?.duration ? Number(data.format.duration) : undefined,
    video: v ? `${v.codec_name} ${v.width}x${v.height} ${fps(v.r_frame_rate) ?? '?'}fps` : undefined,
    audio: a ? `${a.codec_name} ${a.sample_rate}Hz ${a.channels}ch` : undefined,
    hasAudio: Boolean(a),
  }
}

// The ebur128 filter prints a summary block last; read the final values.
export function parseLoudness(stderr: string): { loudness?: number; truePeak?: number } {
  const all = (re: RegExp) => [...stderr.matchAll(re)].map(m => Number(m[1]))
  const loudness = all(/I:\s+(-?[\d.]+|-inf) LUFS/g).at(-1)
  const peak = all(/Peak:\s+(-?[\d.]+|-inf) dBFS/g).at(-1)
  return { loudness: Number.isFinite(loudness) ? loudness : undefined, truePeak: Number.isFinite(peak) ? peak : undefined }
}

export function ago(mtimeMs: number, now: number): string {
  const min = Math.round((now - mtimeMs) / 60_000)
  return min < 1 ? 'just now' : min < 120 ? `${min} min ago` : `${Math.round(min / 60)} h ago`
}

export function clock(ts: string): string {
  const m = ts.match(/[T ](\d{2}:\d{2}:\d{2})/)
  return m ? m[1] : ts
}

export function formatGroup(g: Scored | Group, withScore: boolean): string {
  const score = withScore && 'score' in g ? `${g.score.toFixed(2)} ` : ''
  const when = g.first ? (g.repeats > 1 && g.last !== g.first ? `${clock(g.first)}→${clock(g.last)}` : clock(g.first)) : ''
  const times = g.repeats > 1 ? ` ×${g.repeats}` : ''
  return `- ${score}${when}${times} ${g.text}  [${g.file}]`
}
