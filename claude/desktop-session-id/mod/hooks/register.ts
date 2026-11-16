import type { Register } from 'claude-code'

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const result = await next(e)
    const id = await $.env.get('CLAUDE_CODE_HOST_SESSION_ID')
    $.ui.status(id ? `desktop: ${id}` : undefined)
    $.command.register({ name: 'did', description: 'Show and copy the Desktop session ID' })
    return result
  })

  on('command.run', { command: 'did' }, async $ => {
    const id = await $.env.get('CLAUDE_CODE_HOST_SESSION_ID')
    if (!id) return { text: 'No Desktop session ID (not running in the desktop app).' }
    const { isCopied } = await $.ui.copy({ text: id })
    return { text: `Desktop session ID: ${id}${isCopied ? ' (copied to clipboard)' : ''}` }
  })
}
