import { expect, mock, test } from 'claude-code/testing'

// The engine hands paths over in the platform's own separators.
const slashes = (path: string) => path.replaceAll('\\', '/')

const world = (
  on: any,
  records: Record<string, string>,
  copy: unknown,
  env: Record<string, string> = { HOME: '/h' },
) => {
  const copies: string[] = []
  const sessions = `${env.HOME ?? env.USERPROFILE ?? 'no-home'}/.claude/sessions`
  mock.env(on, env)
  on('command.register', () => ({ value: { command: 'copy-name' } }))
  on('session.start', (_: unknown, e: any) => ({ cwd: e.cwd }))
  on('session.id', () => ({ value: 'me' }))
  on('fs.list', (_: unknown, e: any) => {
    if (!slashes(e.path).endsWith(sessions)) throw new Error(`ENOENT: ${e.path}`)
    return { value: Object.keys(records).map(name => ({ name, kind: 'file', size: 1 })) }
  })
  on('fs.read', (_: unknown, e: any) => ({ value: records[slashes(e.path).split('/').pop()!] }))
  on('ui.copy', (_: unknown, e: any) => {
    copies.push(e.text)
    return { value: copy }
  })
  return copies
}

const RUN = { command: 'copy-name', args: '' } as any

test('/copy-name copies the name of this session, not of another', async ($, on) => {
  const copies = world(
    on,
    {
      'broken.json': '{',
      '1.json': JSON.stringify({ sessionId: 'other', name: 'other-1' }),
      '2.json': JSON.stringify({ sessionId: 'me', name: 'my-session-2e' }),
    },
    { isCopied: true },
  )
  const { text } = await $.command.run(RUN)
  expect(copies).toEqual(['my-session-2e'])
  expect(text).toBe('Đã copy: my-session-2e')
})

test('/copy-name finds the session under USERPROFILE when HOME is unset', async ($, on) => {
  const copies = world(
    on,
    { '1.json': JSON.stringify({ sessionId: 'me', name: 'windows-session' }) },
    { isCopied: true },
    { USERPROFILE: 'C:/Users/me' },
  )
  await $.command.run(RUN)
  expect(copies).toEqual(['windows-session'])
})

test('/copy-name says so when no home is set', async ($, on) => {
  const copies = world(on, {}, { isCopied: true }, {})
  const { text } = await $.command.run(RUN)
  expect(copies).toEqual([])
  expect(text).toBe('Không tìm thấy tên session.')
})

test('/copy-name says so when nothing was copied', async ($, on) => {
  const copies = world(on, { '1.json': JSON.stringify({ sessionId: 'other', name: 'x' }) }, { isCopied: true })
  const { text } = await $.command.run(RUN)
  expect(copies).toEqual([])
  expect(text).toBe('Không tìm thấy tên session.')
})

test('/copy-name shows the name when the clipboard refuses', async ($, on) => {
  world(on, { '1.json': JSON.stringify({ sessionId: 'me', name: 'n' }) }, { isCopied: false, reason: 'no-clipboard' })
  const { text } = await $.command.run(RUN)
  expect(text).toBe('Không copy được (no-clipboard): n')
})
