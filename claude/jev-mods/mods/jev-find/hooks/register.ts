import type { Register } from 'claude-code'

const URL = 'https://api.typesafe.ai/v1/systemone'
const TOOL = 'mcp__jev-find__find_files'
const MAX_CANDIDATES = 60
const BATCH = 20
const MATCH_LINES = 5
const LINES_PER_FILE = 200
const LINE_CHARS = 160
const STRONG = 1.5

const LEVELS = [
  'Unrelated: the file has nothing to do with what `query` is looking for; the keyword matches are incidental.',
  'Mentions it: the file references the topic (an import, a call, a test fixture, docs) but the code `query` is looking for lives elsewhere.',
  'Related: the file contains part of the logic `query` is looking for, or code that works closely with it.',
  'This is it: the file is where the code `query` is looking for is defined or implemented.',
]

type Candidate = { path: string; hits: number; matches: string[]; best: string }
type Ranked = Candidate & { score: number }

async function apiKey($: any): Promise<string | undefined> {
  const fromEnv = await $.env.get('TYPESAFE_API_KEY')
  if (fromEnv) return fromEnv
  const env = (await $.settings.read())['env'] as Record<string, unknown> | undefined
  const value = env?.['TYPESAFE_API_KEY']
  return typeof value === 'string' && value ? value : undefined
}

function patternArgs(keywords: string[]): string[] {
  return keywords.flatMap(k => ['-e', k])
}

// ripgrep honours .gitignore, so node_modules, dist and the like are skipped.
type Line = { n: number; text: string; kinds: number }

// Without ripgrep on $PATH, fall back to git grep (still honours .gitignore),
// then to plain grep -r outside a git repository. All print path:line:text.
async function search($: any, root: string, keywords: string[]): Promise<string> {
  const opts = { cwd: root, timeoutMs: 15_000 }
  const patterns = patternArgs(keywords)
  try {
    const run = await $.process.run(
      ['rg', '-n', '--no-heading', '--with-filename', '-i', '-F', '--no-messages', '--max-filesize', '500K', '-m', String(LINES_PER_FILE), ...patterns, '.'],
      opts,
    )
    if (run.exitCode > 1) throw new Error(`rg failed: ${run.stderr.slice(0, 200)}`)
    return run.stdout
  } catch (error) {
    if (!String(error instanceof Error ? error.message : error).includes('ENOENT')) throw error
  }
  const git = await $.process.run(
    ['git', 'grep', '-n', '-I', '-i', '-F', '--untracked', '-m', String(LINES_PER_FILE), ...patterns, '--', '.'],
    opts,
  )
  if (git.exitCode <= 1) return git.stdout
  const grep = await $.process.run(
    ['grep', '-rnIiFs', '--exclude-dir=.git', '--exclude-dir=node_modules', '-m', String(LINES_PER_FILE), ...patterns, '.'],
    opts,
  )
  if (grep.exitCode > 1 && !grep.stdout) throw new Error(`grep failed: ${grep.stderr.slice(0, 200)}`)
  return grep.stdout
}

// Files are ranked by how many different keywords they match, so one generic
// keyword repeated many times cannot push out a file that matches several.
// Each file sends the lines that match the most different keywords.
async function findCandidates($: any, root: string, keywords: string[]): Promise<Candidate[]> {
  const stdout = await search($, root, keywords)
  const lowered = keywords.map(k => k.toLowerCase())
  const files = new Map<string, { kinds: Set<number>; lines: Line[] }>()
  for (const raw of stdout.split('\n')) {
    const m = raw.match(/^(.+?):(\d+):(.*)$/)
    if (!m) continue
    const path = m[1].replace(/^\.\//, '')
    const text = m[3].toLowerCase()
    const found = lowered.map((k, i) => (text.includes(k) ? i : -1)).filter(i => i >= 0)
    const file = files.get(path) ?? { kinds: new Set<number>(), lines: [] }
    found.forEach(i => file.kinds.add(i))
    file.lines.push({ n: Number(m[2]), text: m[3].trim().slice(0, LINE_CHARS), kinds: found.length })
    files.set(path, file)
  }
  return [...files.entries()]
    .map(([path, f]) => {
      const ranked = [...f.lines].sort((a, b) => b.kinds - a.kinds || a.n - b.n)
      return {
      path,
      kinds: f.kinds.size,
      hits: f.lines.length,
      best: ranked[0] ? `${ranked[0].n}: ${ranked[0].text}` : '',
      matches: ranked
        .slice(0, MATCH_LINES)
        .sort((a, b) => a.n - b.n)
        .map(l => `${l.n}: ${l.text}`),
      }
    })
    .sort((a, b) => b.kinds - a.kinds || b.hits - a.hits)
    .slice(0, MAX_CANDIDATES)
    .map(({ kinds, ...c }) => c)
}

async function scoreBatch($: any, key: string, query: string, batch: Candidate[]): Promise<number[]> {
  const questions: Record<string, unknown> = {}
  batch.forEach((_, i) => {
    questions[`f${i}`] = {
      type: 'score',
      instructions: `A developer is looking for code in a repository. How relevant is the file \`files[${i}]\` (its path and the lines that matched the search keywords) to what \`query\` describes?`,
      criteria: LEVELS,
    }
  })
  const response = await $.http.fetch(URL, {
    method: 'POST',
    headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
    body: JSON.stringify({
      model: 'jev-latest',
      state: { query, files: batch.map(c => ({ path: c.path, matching_lines: c.matches })) },
      questions,
    }),
  })
  if (!response.ok) throw new Error(`Jev ${response.status}: ${String(response.text).slice(0, 120)}`)
  const answers = JSON.parse(response.text).answers
  return batch.map((_, i) => Number(answers[`f${i}`]?.score ?? 0))
}

function format(ranked: Ranked[], limit: number, note: string): string {
  const shown = ranked.slice(0, limit)
  const rows = shown.map(r => {
    const first = r.best ? `\n    ${r.best}` : ''
    return `- ${r.path}  (relevance ${r.score.toFixed(2)}/3, ${r.hits} hits)${first}`
  })
  return [note, ...rows].join('\n')
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.tool.register({
      name: 'find_files',
      // Kept in the prompt's tool list: behind ToolSearch the model never reached for it.
      isDeferred: false,
      description:
        'Locate code by meaning ("where is X handled / defined / wired up") when you do not yet know which file it lives in. Use it before exploring with grep -r, rg or find across the repo: ripgrep collects candidates from your keywords, then the Jev model ranks them by relevance (0 to 3), so you open only the top few. Give several keywords, including likely identifiers and synonyms. For an exact identifier or string whose occurrences you need, plain grep is still the right tool.',
      inputSchema: {
        type: 'object',
        properties: {
          query: { type: 'string', description: 'What you are looking for, in plain words, e.g. "where the export resolution presets are defined".' },
          keywords: { type: 'array', items: { type: 'string' }, description: 'Literal search terms (case-insensitive): identifiers, strings, synonyms. 2 to 8 is typical.' },
          path: { type: 'string', description: 'Directory to search; defaults to the session working directory.' },
          limit: { type: 'number', description: 'How many files to return (default 5, max 15).' },
        },
        required: ['query', 'keywords'],
      },
    })
    return next(e)
  })

  on('tool.call', { tool: TOOL }, async ($, e: any) => {
    const started = Date.now()
    const query = String(e.query ?? '')
    const keywords = (Array.isArray(e.keywords) ? e.keywords : []).map(String).filter((k: string) => k.trim())
    const limit = Math.min(Math.max(Number(e.limit) || 5, 1), 15)
    if (!query || keywords.length === 0) return { result: 'find_files needs a query and at least one keyword.' }

    const cwd = await $.session.cwd()
    const root = typeof e.path === 'string' && e.path ? (e.path.startsWith('/') ? e.path : `${cwd}/${e.path}`) : cwd

    let candidates: Candidate[]
    try {
      candidates = await findCandidates($, root, keywords)
    } catch (error) {
      return { result: `find_files could not search ${root}: ${error instanceof Error ? error.message : String(error)}` }
    }
    if (candidates.length === 0) return { result: `No files under ${root} match any of: ${keywords.join(', ')}. Try other keywords.` }

    const byHits = (note: string) => format(candidates.map(c => ({ ...c, score: 0 })), limit, note)
    const key = await apiKey($)
    if (!key) return { result: byHits('TYPESAFE_API_KEY is not set; files ordered by keyword hits only:') }

    try {
      const batches: Candidate[][] = []
      for (let i = 0; i < candidates.length; i += BATCH) batches.push(candidates.slice(i, i + BATCH))
      const scores = (await Promise.all(batches.map(b => scoreBatch($, key, query, b)))).flat()
      const ranked = candidates.map((c, i) => ({ ...c, score: scores[i] })).sort((a, b) => b.score - a.score || b.hits - a.hits)
      const ms = Date.now() - started
      const strong = ranked.filter(r => r.score >= STRONG).length
      $.ui.log(`jev-find: ${candidates.length} candidates ranked in ${ms} ms, top ${ranked[0].path} (${ranked[0].score.toFixed(2)})`)
      const note = strong
        ? `Jev ranked ${candidates.length} candidate files in ${ms} ms. Most relevant first:`
        : `Jev ranked ${candidates.length} candidate files in ${ms} ms, but none scored as clearly relevant (all below ${STRONG}/3). Consider other keywords. Best guesses:`
      return { result: format(ranked, limit, note) }
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      $.ui.log(`jev-find: Jev failed (${message}), falling back to keyword hits`)
      return { result: byHits(`Jev ranking failed (${message}); files ordered by keyword hits only:`) }
    }
  })
}
