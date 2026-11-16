export type Ranked = { name: string; p: number }
export type Pick = {
  status: 'picked' | 'none' | 'error'
  top: Ranked[]
  ms: number
  error?: string
}

declare module 'claude-code' {
  interface PluginState {
    'jev-skill-picker': { last: Pick | null; isHidden: boolean }
  }
}
