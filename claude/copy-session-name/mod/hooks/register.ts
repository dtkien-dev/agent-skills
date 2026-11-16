import type { EngineInterface, Register } from 'claude-code'

// The API has no call for the session's name: the engine keeps it in its
// per-process record, <config dir>/sessions/<pid>.json.
const sessionName = async ($: EngineInterface): Promise<string | undefined> => {
  // Windows sets USERPROFILE; HOME exists there only under a POSIX-like shell.
  const home = (await $.env.get('HOME')) ?? (await $.env.get('USERPROFILE'))
  const config = (await $.env.get('CLAUDE_CONFIG_DIR')) ?? (home && `${home}/.claude`)
  if (!config) return undefined

  const dir = `${config}/sessions`
  const id = await $.session.id()

  for (const entry of await $.fs.list(dir)) {
    if (!entry.name.endsWith('.json')) continue

    try {
      const record = JSON.parse(await $.fs.read(`${dir}/${entry.name}`))
      if (record.sessionId === id && typeof record.name === 'string') return record.name
    } catch {
      // Another session may be rewriting its record: not the one wanted.
    }
  }
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    await $.command.register({
      name: 'copy-name',
      description: "Copy this session's name to the clipboard",
    })

    return next(e)
  })

  on('command.run', { command: 'copy-name' }, async $ => {
    const name = await sessionName($)
    if (name === undefined) return { text: 'Không tìm thấy tên session.' }

    const copied = await $.ui.copy({ text: name })

    return { text: copied.isCopied ? `Đã copy: ${name}` : `Không copy được (${copied.reason}): ${name}` }
  })
}
