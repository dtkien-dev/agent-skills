import { atom, read, update } from 'claude-code'
import type { Register } from 'claude-code'

import type { Pick, Ranked } from '../types'

const URL = 'https://api.typesafe.ai/v1/systemone'
const MIN_PROBABILITY = 0.5
const NONE = 'none'
const ACCENT = 'suggestion'
const ALSO_MIN = 0.1
const BAR_CELLS = 10
const PREVIOUS_CHARS = 1500

const last = atom({ plugin: 'jev-skill-picker', key: 'last' } as const, null)
const isHidden = atom({ plugin: 'jev-skill-picker', key: 'isHidden' } as const, false)

type Skill = { name: string; description: string; isMcp: boolean }

async function apiKey($: any): Promise<string | undefined> {
  const fromEnv = await $.env.get('TYPESAFE_API_KEY')
  if (fromEnv) return fromEnv
  const env = (await $.settings.read())['env'] as Record<string, unknown> | undefined
  const value = env?.['TYPESAFE_API_KEY']
  return typeof value === 'string' && value ? value : undefined
}

// Skills are the user and plugin commands, plus MCP prompts: a server's own
// workflow (e.g. StoryCapture's write_demo_video) competes with the skills.
async function listSkills($: any): Promise<Skill[]> {
  const commands = await $.command.list()
  return commands
    .filter((c: any) => c.source === 'user' || c.source === 'plugin' || c.source === 'mcp')
    .map((c: any) => ({ name: c.name, description: c.description || c.name, isMcp: c.source === 'mcp' }))
    .slice(0, 254)
}

// Short replies ("làm hướng 1", "do P2") only make sense next to what the agent last said.
async function previousAgentMessage($: any): Promise<string> {
  const messages = await $.session.messages().catch(() => [])
  if (!Array.isArray(messages)) return ''
  const last = [...messages].reverse().find((m: any) => m.role === 'assistant' && m.text.trim())
  return last ? last.text.trim().slice(-PREVIOUS_CHARS) : ''
}

async function rankSkills($: any, key: string, prompt: string, skills: Skill[]): Promise<Ranked[]> {
  const root: string = await $.session.root()
  const state = { prompt, project: root.split('/').filter(Boolean).at(-1) ?? '', previous_agent_message: await previousAgentMessage($) }
  const criteria: Record<string, string> = {}
  for (const s of skills) criteria[s.name] = s.description
  criteria[NONE] = 'No listed skill fits; the request is ordinary conversation or coding that needs no specialised skill.'
  const response = await $.http.fetch(URL, {
    method: 'POST',
    headers: { authorization: `Bearer ${key}`, 'content-type': 'application/json' },
    body: JSON.stringify({
      model: 'jev-latest',
      state,
      questions: {
        skill: {
          type: 'choice',
          instructions:
            'Which one skill should a coding agent load to handle the user\'s request in `prompt`, working in `project`? Short replies ("do option 1", "làm P2 đi", "ok, go ahead") continue the conversation, so read `previous_agent_message` to see what work the request actually starts. Pick the skill whose description best matches that work, or none when no skill clearly applies.',
          criteria,
        },
      },
    }),
  })
  if (!response.ok) throw new Error(`Jev ${response.status}: ${String(response.text).slice(0, 120)}`)
  const probabilities = JSON.parse(response.text).answers.skill.probabilities as Record<string, number>
  return Object.entries(probabilities)
    .map(([name, p]) => ({ name, p }))
    .sort((a, b) => b.p - a.p)
}

const percent = (p: number) => `${Math.round(p * 100)}%`
const bar = (p: number) => {
  const filled = Math.round(p * BAR_CELLS)
  return { filled: '█'.repeat(filled), empty: '░'.repeat(BAR_CELLS - filled) }
}

export const register: Register = on => {
  on('prompt.submit', async ($, e, next) => {
    const text = e.text.trim()
    const typed = e.origin.kind === 'composer' || e.origin.kind === 'bridge'
    if (!typed || text.length < 8 || text.startsWith('/')) return next(e)

    const started = Date.now()
    try {
      const key = await apiKey($)
      if (!key) return next(e)
      const skills = await listSkills($)
      const ranked = await rankSkills($, key, text, skills)
      const best = ranked[0]
      const picked = best.name !== NONE && best.p >= MIN_PROBABILITY
      const top = ranked.filter(r => r.name !== NONE).slice(0, 3)
      const pick: Pick = { status: picked ? 'picked' : 'none', top, ms: Date.now() - started }
      await update($, last, () => pick)
      await update($, isHidden, () => false)
      $.ui.log(`jev-skill-picker: ${best.name} (p=${best.p.toFixed(2)}, ${pick.ms} ms)`, { to: 'debug' })
      if (!picked) {
        $.ui.status(undefined)
        return next(e)
      }
      $.ui.status(`skill: ${best.name}`)
      const isMcp = skills.some(s => s.name === best.name && s.isMcp)
      const hint = isMcp
        ? `Skill picker (Jev, p=${best.p.toFixed(2)}): this request matches the MCP prompt \`/${best.name}\`, a workflow its server defines. You cannot run the prompt yourself: follow the workflow it describes, reading that server's guide tools and instructions before acting, unless it clearly does not apply.`
        : `Skill picker (Jev, p=${best.p.toFixed(2)}): the \`${best.name}\` skill likely fits this request. Load it with the Skill tool before starting, unless it clearly does not apply.`
      return next({ ...e, context: [...(e.context ?? []), hint] })
    } catch (error) {
      const message = error instanceof Error ? error.message : String(error)
      await update($, last, () => ({ status: 'error', top: [], ms: Date.now() - started, error: message }))
      await update($, isHidden, () => false)
      $.ui.log(`jev-skill-picker: skipped (${message})`, { to: 'debug' })
      return next(e)
    }
  })

  // The pick concerns the request in flight; once the turn ends the band makes room.
  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    if (e.agentId === undefined) {
      await update($, isHidden, () => true)
      $.ui.status(undefined)
    }
    return result
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const pick = await read($, last)
    if (e.props.hasSurvey || pick === null || (await read($, isHidden))) return next(e)

    const { Box, Button, Text } = $.ui.resolve(e)
    const hide = <Button key="hide" label="Ẩn" role="dismiss" plain dimColor onPress={() => update($, isHidden, () => true)} />
    const label = (
      <Text>
        <Text bold color={ACCENT}>Jev</Text>
        <Text dimColor> · skill</Text>
      </Text>
    )

    if (pick.status === 'error') {
      return (
        <Box flexDirection="row" columnGap={3} paddingX={1}>
          {label}
          <Text color="warning" wrap="truncate-end">Bỏ qua: {pick.error}</Text>
          {hide}
        </Box>
      )
    }

    // No fit is the common case; it needs no band.
    const [best, ...rest] = pick.top
    if (pick.status === 'none' || !best) return next(e)

    const { filled, empty } = bar(best.p)
    const alternatives = rest.filter(r => r.p >= ALSO_MIN).map(r => `${r.name} ${percent(r.p)}`).join(', ')
    return (
      <Box flexDirection="row" flexWrap="wrap" columnGap={3} paddingX={1}>
        {label}
        <Text>
          <Text bold>{best.name}</Text>{' '}
          <Text color={ACCENT}>{filled}</Text>
          <Text dimColor>{empty}</Text> {percent(best.p)}
        </Text>
        {alternatives ? <Text dimColor>cũng hợp: {alternatives}</Text> : null}
        {hide}
      </Box>
    )
  })
}
