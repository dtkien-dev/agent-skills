import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Suggestion } from '../types'
import { candidatesFor, pickTop, type Repo } from './lib'

const URL = 'https://api.typesafe.ai/v1/systemone'
const MIN_PROBABILITY = 0.1
const MAX_SHOWN = 3
const ANSWER_CHARS = 2500
const ACCENT = 'suggestion'

const INSTRUCTIONS =
  'The coding agent just finished a turn and replied with `last_agent_message` (`repo` is the git state now). Which of `candidates` is the user most likely to send as their very next message? Prefer a step the agent offered, asked for, or that the work it reports is ready for; pick none when no candidate fits.'

const suggestions = atom({ plugin: 'jev-next', key: 'suggestions' } as const, null)

async function apiKey($: any): Promise<string | undefined> {
  const fromEnv = await $.env.get('TYPESAFE_API_KEY')
  if (fromEnv) return fromEnv
  const env = (await $.settings.read())['env'] as Record<string, unknown> | undefined
  const value = env?.['TYPESAFE_API_KEY']
  return typeof value === 'string' && value ? value : undefined
}

async function git($: any, args: string[]): Promise<string | null> {
  const run = await $.process.run(['git', ...args], { timeoutMs: 5_000 }).catch(() => null)
  return run && run.exitCode === 0 ? run.stdout.trim() : null
}

async function repoState($: any): Promise<Repo | null> {
  const branch = await git($, ['rev-parse', '--abbrev-ref', 'HEAD'])
  if (branch === null) return null
  const status = (await git($, ['status', '--porcelain'])) ?? ''
  const count = async (range: string) => {
    const out = await git($, ['rev-list', '--count', range])
    return out === null ? null : Number(out)
  }
  return {
    branch,
    dirty: status ? status.split('\n').length : 0,
    aheadOfMain: branch === 'main' ? 0 : await count('main..HEAD'),
    unpushed: await count('@{u}..HEAD'),
  }
}

// Bumped by every prompt, so a late answer for an old turn is dropped.
let generation = 0

async function suggest($: any, answer: string, mine: number) {
  try {
    const key = await apiKey($)
    if (!key) return
    const repo = await repoState($)
    const candidates = candidatesFor(repo, answer)
    const criteria: Record<string, string> = {}
    candidates.forEach((_, i) => (criteria[`c${i}`] = `Send \`candidates[${i}]\``))
    criteria.none = 'Something else: a new request, a question or feedback not in `candidates`.'
    const started = Date.now()
    const response = await $.http.fetch(URL, {
      method: 'POST',
      headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
      body: JSON.stringify({
        model: 'jev-latest',
        state: { last_agent_message: answer.slice(-ANSWER_CHARS), repo, candidates: candidates.map(c => c.text) },
        questions: { next: { type: 'choice', instructions: INSTRUCTIONS, criteria } },
      }),
    })
    if (!response.ok) throw new Error(`Jev ${response.status}: ${String(response.text).slice(0, 120)}`)
    const probabilities = JSON.parse(response.text).answers.next.probabilities as Record<string, number>
    if (mine !== generation) return
    const top: Suggestion[] = pickTop(candidates, probabilities, MIN_PROBABILITY, MAX_SHOWN)
    $.ui.log(`jev-next: ${top.map(s => `${s.label} ${s.p.toFixed(2)}`).join(' | ') || 'nothing fits'} (${Date.now() - started} ms)`, { to: 'debug' })
    await update($, suggestions, () => (top.length ? top : null))
  } catch (error) {
    $.ui.log(`jev-next: skipped (${error instanceof Error ? error.message : String(error)})`, { to: 'debug' })
  }
}

export const register: Register = on => {
  on('prompt.submit', async ($, e, next) => {
    generation++
    await update($, suggestions, () => null)
    return next(e)
  })

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    if (e.agentId !== undefined || e.reason !== 'answer' || !e.answer.trim()) return result
    const mine = ++generation
    void suggest($, e.answer, mine)
    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const list = await read($, suggestions)
    if (e.props.hasSurvey || !list) return next(e)
    const { Box, Button, Text } = $.ui.resolve(e)
    const take = async (text: string) => {
      await update($, suggestions, () => null)
      await $.prompt.fill({ text })
    }
    // Digits answer a band Button while the composer is empty: 1 then Enter sends the top pick.
    return (
      <Box flexDirection="row" flexWrap="wrap" columnGap={3} paddingX={1}>
        <Text>
          <Text bold color={ACCENT}>Jev</Text>
          <Text dimColor> · tiếp theo</Text>
        </Text>
        {list.map((s, i) => (
          <Button
            key={`s${i}`}
            label={s.label}
            hotkey={String(i + 1)}
            plain
            variant={i === 0 ? 'primary' : 'secondary'}
            dimColor={i > 0}
            onPress={() => take(s.text)}
          />
        ))}
        <Button key="hide" label="Ẩn" role="dismiss" plain dimColor onPress={() => update($, suggestions, () => null)} />
      </Box>
    )
  })
}
