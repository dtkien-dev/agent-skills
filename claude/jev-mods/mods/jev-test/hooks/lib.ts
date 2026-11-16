// Pure helpers: secret candidates, redaction, guarded paths, coverage dimensions.

export type Candidate = {
  kind: 'jwt' | 'private-key' | 'aws-key' | 'bearer' | 'assignment'
  line: number
  // The line with the value replaced by its shape, safe to show or send.
  masked: string
  // Whether the pattern alone is conclusive (no judgment needed).
  isCertain: boolean
}

type Pattern = { kind: Candidate['kind']; re: RegExp; isCertain: boolean; group: number }

const PATTERNS: Pattern[] = [
  { kind: 'private-key', re: /-----BEGIN [A-Z ]*PRIVATE KEY-----/g, isCertain: true, group: 0 },
  { kind: 'jwt', re: /eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,}/g, isCertain: true, group: 0 },
  { kind: 'aws-key', re: /\b(?:AKIA|ASIA)[0-9A-Z]{16}\b/g, isCertain: true, group: 0 },
  { kind: 'bearer', re: /\bBearer\s+([A-Za-z0-9._~+/-]{20,}=*)/g, isCertain: true, group: 1 },
  {
    kind: 'assignment',
    re: /\b[\w-]*(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|credential)[\w-]*["']?\s*[:=]\s*["']([^"'\s]{6,})["']/gi,
    isCertain: false,
    group: 1,
  },
]

// Values that are plainly not a credential: templates, masks, sample words.
const PLACEHOLDER = /^(?:<[^>]*>|\$\{[^}]*\}|\{\{[^}]*\}\}|\{[^}]*\}|%\(?\w+\)?s?|[x*.#_-]+|(?:your|my|example|sample|dummy|fake|placeholder|changeme|redacted|todo|none|null|undefined)\b.*)$/i

export function shape(value: string): string {
  const kinds = [/[a-z]/.test(value) && 'lower', /[A-Z]/.test(value) && 'upper', /\d/.test(value) && 'digits', /[^A-Za-z0-9]/.test(value) && 'symbols']
    .filter(Boolean)
    .join('+')
  return `<value: ${value.length} chars, ${kinds}>`
}

export function findSecrets(text: string): Candidate[] {
  const out: Candidate[] = []
  const lines = text.split('\n')
  lines.forEach((raw, i) => {
    for (const p of PATTERNS) {
      for (const m of raw.matchAll(p.re)) {
        const value = m[p.group]
        if (!value || (p.kind === 'assignment' && PLACEHOLDER.test(value))) continue
        const masked = mask(raw, shape).trim().slice(0, 240)
        out.push({ kind: p.kind, line: i + 1, masked, isCertain: p.isCertain })
      }
    }
  })
  return out
}

// Replaces every candidate value, conclusive or not, before text leaves the machine.
export function redact(text: string): string {
  return mask(text, () => '[REDACTED]')
}

function mask(text: string, replacement: (value: string) => string): string {
  let out = text
  for (const p of PATTERNS) {
    out = out.replace(p.re, (match: string, ...groups: unknown[]) => {
      const value = p.group === 0 ? match : groups[p.group - 1]
      if (typeof value !== 'string' || (p.kind === 'assignment' && PLACEHOLDER.test(value))) return match
      return match.replace(value, replacement(value))
    })
  }
  return out
}

// Where interactive-test writes scripts, records and evidence.
const GUARDED = /(^|\/)(test-runs|api-collection|plans|discussion)\//

export function isGuarded(path: string): boolean {
  return GUARDED.test(path)
}

export const DIMENSIONS: Record<string, string> = {
  happy: 'the main successful flow, end to end',
  validation: 'invalid, missing or malformed input and the rejection it should get',
  boundary: 'boundary values: empty, minimum, maximum, just past a limit, long or special-character input',
  access: 'authentication and authorization: signed out, wrong role, another user\'s data',
  errors: 'error handling: downstream failure, timeout, not found, empty states',
  repeat: 'repeated actions: double submit, retry, refresh mid-flow, idempotency',
  persistence: 'state verification: the change is really stored and shows after reload or in a follow-up read',
}

export function clip(text: string, max: number): string {
  return text.length > max ? `${text.slice(0, max)}\n[... ${text.length - max} more chars cut]` : text
}
