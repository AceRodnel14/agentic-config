// Estimated API cost and context fill per subagent. List prices in USD per million tokens, from
// Anthropic's pricing (as of PRICES_AS_OF). It is an estimate: on a subscription plan nothing is
// billed per token, cache writes are priced at the 5-minute rate (1.25x input; 1-hour writes cost
// 2x and are undercounted), and an unknown model gets no figure.

export const PRICES_AS_OF = '2026-10-06'

type Price = {
  match: RegExp
  input: number
  output: number
  cacheRead: number
  window: number
  // Haiku 5.5 charges more above 100K prompt tokens.
  long?: { above: number; input: number; output: number }
}

const M = 1_000_000

export const PRICES: readonly Price[] = [
  { match: /fable-5-1|mythos-5-1/, input: 10, output: 50, cacheRead: 0.25, window: M },
  { match: /(fable|mythos)-5(?!-)/, input: 10, output: 50, cacheRead: 1, window: M },
  { match: /opus-5-5/, input: 4, output: 20, cacheRead: 0.2, window: M },
  { match: /opus-(5|4-8|4-7|4-6)(\b|$)/, input: 5, output: 25, cacheRead: 0.5, window: M },
  { match: /sonnet-5-5/, input: 2, output: 10, cacheRead: 0.2, window: M },
  { match: /sonnet-5(\b|$)/, input: 2, output: 10, cacheRead: 0.2, window: M },
  { match: /sonnet-4-6/, input: 3, output: 15, cacheRead: 0.3, window: M },
  {
    match: /haiku-5-5/,
    input: 0.1,
    output: 0.5,
    cacheRead: 0.01,
    window: M,
    long: { above: 100_000, input: 0.5, output: 2.5 },
  },
  { match: /haiku-4-5/, input: 1, output: 5, cacheRead: 0.1, window: 200_000 },
]

export type Usage = {
  input_tokens: number
  output_tokens: number
  cache_read_input_tokens: number
  cache_creation_input_tokens: number
}

export function priceOf(model: string): Price | undefined {
  return PRICES.find(p => p.match.test(model))
}

/** Input tokens the request was answered over: what fills the context window. */
export function promptTokens(u: Usage): number {
  return u.input_tokens + u.cache_read_input_tokens + u.cache_creation_input_tokens
}

/** One response's estimated cost in USD, or undefined for a model not in the table. */
export function costOf(model: string, u: Usage): number | undefined {
  const p = priceOf(model)
  if (!p) return undefined
  const isLong = p.long !== undefined && promptTokens(u) > p.long.above
  const input = isLong ? p.long!.input : p.input
  const output = isLong ? p.long!.output : p.output
  const read = isLong ? p.cacheRead * (p.long!.input / p.input) : p.cacheRead
  return (
    (u.input_tokens * input + u.output_tokens * output + u.cache_read_input_tokens * read + u.cache_creation_input_tokens * input * 1.25) /
    M
  )
}

/**
 * Context fill as a whole percentage, over the subagent model's own window from the table; the
 * session's window (the main model's) is only the fallback for a model the table doesn't know.
 */
export function contextPct(model: string, u: Usage, sessionWindow?: number): number | undefined {
  const window = priceOf(model)?.window ?? sessionWindow
  if (!window) return undefined
  return Math.min(100, Math.round((promptTokens(u) / window) * 100))
}

export function money(usd: number | undefined): string {
  if (usd === undefined) return '≈ ? est.'
  if (usd < 0.01) return '≈ <$0.01 est.'
  return `≈ $${usd.toFixed(2)} est.`
}
