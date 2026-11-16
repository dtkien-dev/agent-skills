// Candidate next prompts after a turn: the user's habitual follow-ups (gated
// by repo facts code can check) plus the options the agent's answer offered.

export type Repo = { branch: string; dirty: number; aheadOfMain: number | null; unpushed: number | null }
export type Candidate = { text: string; label: string }

const TAIL_LINES = 40
const MAX_OPTIONS = 6
const LABEL_CHARS = 48

const LINE_OPTION = /^\s*(?:[-*]\s+)?(?:#+\s*)?(?:\*\*)?\(?([A-E]|\d{1,2})[.):](?:\*\*)?\s+(.{3,})$/gm
const WORD_OPTION = /\b(hướng|phương án|option|mục)\s+([A-E]|\d{1,2})\b/gi
const PHASE = /\b(giai đoạn|đợt|phase|P)\s?(\d{1,2})\b/gi

function clip(text: string, n: number): string {
  return text.length > n ? `${text.slice(0, n - 1)}…` : text
}

function plain(text: string): string {
  return text.replace(/[*`_]/g, '').replace(/\s+/g, ' ').trim()
}

// Options the answer's closing lines offer: "1. ...", "**B)** ...", "hướng 2", "giai đoạn 3".
export function extractOptions(answer: string): Candidate[] {
  const tail = answer.trim().split('\n').slice(-TAIL_LINES).join('\n')
  const out: Candidate[] = []
  const seen = new Set<string>()
  for (const m of tail.matchAll(LINE_OPTION)) {
    if (seen.has(m[1])) continue
    seen.add(m[1])
    const item = plain(m[2])
    out.push({ text: `làm mục ${m[1]}: ${item}`, label: `${m[1]}. ${clip(item, LABEL_CHARS)}` })
  }
  for (const m of tail.matchAll(WORD_OPTION)) {
    if (seen.has(m[2])) continue
    seen.add(m[2])
    const text = `làm ${m[1].toLowerCase()} ${m[2]}`
    out.push({ text, label: text })
  }
  const phases = new Map<string, number>()
  for (const m of tail.matchAll(PHASE)) {
    const word = m[1].toUpperCase() === 'P' ? 'P' : m[1].toLowerCase()
    phases.set(word, Math.max(phases.get(word) ?? 0, Number(m[2])))
  }
  for (const [word, n] of phases) {
    const text = word === 'P' ? `làm P${n} đi` : `làm ${word} ${n} đi`
    out.push({ text, label: text })
  }
  return out.slice(0, MAX_OPTIONS)
}

// The follow-ups this user types most, each offered only when the repo allows it.
export function habitCandidates(repo: Repo | null, answer: string): Candidate[] {
  const out: Candidate[] = []
  const add = (text: string) => out.push({ text, label: text })
  if (repo && repo.dirty > 0) add('commit tách theo phần rồi merge main')
  if (repo && repo.dirty === 0 && repo.branch !== 'main' && (repo.aheadOfMain ?? 0) > 0) add('push rồi merge main')
  if (repo && repo.dirty === 0 && repo.branch === 'main' && (repo.unpushed ?? 0) > 0) add('push lên đi')
  if (/\b(push|PR|CI|merge)/i.test(answer)) add('check CI đi')
  add('restart dev giúp mình')
  add('chúng ta có thể làm gì tiếp theo?')
  return out
}

export function candidatesFor(repo: Repo | null, answer: string): Candidate[] {
  const all = [...extractOptions(answer), ...habitCandidates(repo, answer)]
  const seen = new Set<string>()
  return all.filter(c => !seen.has(c.text) && seen.add(c.text))
}

// Top picks from Jev's distribution over candidates (`c<i>`) and `none`.
export function pickTop(candidates: Candidate[], probabilities: Record<string, number>, min: number, max: number): (Candidate & { p: number })[] {
  return candidates
    .map((c, i) => ({ ...c, p: Number(probabilities[`c${i}`] ?? 0) }))
    .filter(c => c.p >= min)
    .sort((a, b) => b.p - a.p)
    .slice(0, max)
}
