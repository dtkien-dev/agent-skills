export type Suggestion = { text: string; label: string; p: number }

declare module 'claude-code' {
  interface PluginState {
    'jev-next': { suggestions: Suggestion[] | null }
  }
}
