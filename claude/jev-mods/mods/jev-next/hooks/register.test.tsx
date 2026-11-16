import { expect, test } from 'claude-code/testing'

import { candidatesFor, extractOptions, habitCandidates, pickTop } from './lib'

test('reads numbered and lettered options from the closing lines', () => {
  const answer = 'Đã xong phần upload.\n\nCòn lại:\n1. **Dọn route cũ** trong web\n2. Thêm test cho HLS\n\nB) giữ nguyên'
  const options = extractOptions(answer)
  expect(options.map(o => o.text)).toEqual(['làm mục 1: Dọn route cũ trong web', 'làm mục 2: Thêm test cho HLS', 'làm mục B: giữ nguyên'])
  expect(options[0].label).toBe('1. Dọn route cũ trong web')
})

test('offers the furthest phase and named directions', () => {
  const answer = 'Giai đoạn 2 xong. Giai đoạn 3 sẽ làm sidebar. Có 2 hướng: hướng 1 sửa app, hướng 2 bỏ qua.'
  const texts = extractOptions(answer).map(o => o.text)
  expect(texts).toContain('làm giai đoạn 3 đi')
  expect(texts).toContain('làm hướng 1')
  expect(texts).toContain('làm hướng 2')
})

test('gates commit and push on the repo state', () => {
  const dirty = habitCandidates({ branch: 'feat/x', dirty: 3, aheadOfMain: 2, unpushed: null }, 'done').map(c => c.text)
  expect(dirty).toContain('commit tách theo phần rồi merge main')
  expect(dirty).not.toContain('push rồi merge main')
  const clean = habitCandidates({ branch: 'feat/x', dirty: 0, aheadOfMain: 2, unpushed: null }, 'pushed the PR').map(c => c.text)
  expect(clean).toContain('push rồi merge main')
  expect(clean).toContain('check CI đi')
  expect(habitCandidates(null, 'ok').map(c => c.text)).toEqual(['restart dev giúp mình', 'chúng ta có thể làm gì tiếp theo?'])
})

test('keeps the likeliest candidates above the floor, none excluded', () => {
  const candidates = candidatesFor(null, 'Xong.')
  const top = pickTop(candidates, { c0: 0.05, c1: 0.6, none: 0.35 }, 0.1, 3)
  expect(top.map(t => t.text)).toEqual(['chúng ta có thể làm gì tiếp theo?'])
})

function mockWorld(on: any, filled: string[]) {
  on('env.get', async () => ({ value: 'test-key' }))
  on('settings.read', async () => ({ value: {} }))
  on('process.run', async ($: any, e: any) => {
    const args = e.argv.slice(1).join(' ')
    const stdout = args === 'rev-parse --abbrev-ref HEAD' ? 'feat/x' : args === 'status --porcelain' ? '' : '2'
    return { value: { exitCode: 0, stdout, stderr: '' } }
  })
  on('http.fetch', async ($: any, e: any) => {
    const { state } = JSON.parse(e.init.body)
    const probabilities: Record<string, number> = { none: 0.1 }
    state.candidates.forEach((c: string, i: number) => (probabilities[`c${i}`] = c === 'push rồi merge main' ? 0.6 : c === 'check CI đi' ? 0.25 : 0.01))
    return { value: { status: 200, ok: true, headers: {}, text: JSON.stringify({ answers: { next: { type: 'choice', probabilities } } }) } }
  })
  on('turn.complete', async () => ({ text: '' }))
  on('ui.log', async () => ({ value: undefined }))
  on('ui.render', async ($: any, e: any) => {
    const { Box } = $.ui.resolve(e)
    return <Box key="engine" />
  })
  on('prompt.fill', async ($: any, e: any) => {
    filled.push(e.text)
    return { isFilled: true }
  })
}

async function waitFor<T>(read: () => Promise<T | undefined>): Promise<T> {
  for (let i = 0; i < 50; i++) {
    const found = await read()
    if (found !== undefined) return found
    await new Promise(r => setTimeout(r, 10))
  }
  throw new Error('timed out')
}

for (const surface of ['terminal', 'desktop'] as const) {
  test(`band numbers the picks and fills the prompt on ${surface}`, async ($, on) => {
    const filled: string[] = []
    mockWorld(on, filled)
    await $.turn.complete({ answer: 'Đã commit 3 phần và push nhánh feat/x.', reason: 'answer', durationMs: 1, isAborted: false, turnId: 't1' } as any)
    const ui: any = await ($.ui as any).mount({ plugin: 'jev-next', surface, component: 'AbovePrompt', props: { hasSurvey: false } })
    await waitFor(() => ui.find({ type: 'Button', key: 's0' }))
    const buttons = await ui.findAll({ type: 'Button' })
    expect(buttons.map((b: any) => [b.props.label, b.props.hotkey])).toEqual([
      ['push rồi merge main', '1'],
      ['check CI đi', '2'],
      ['Ẩn', undefined],
    ])
    await ui.press({ key: 's0' })
    expect(filled).toEqual(['push rồi merge main'])
    expect(await ui.find({ type: 'Button' })).toBeUndefined()
  })
}
