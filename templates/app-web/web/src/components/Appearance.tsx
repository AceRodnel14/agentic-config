import { useEffect, useRef, useState, useSyncExternalStore } from 'react'

import {
  applyTheme,
  cacheTheme,
  COLOR_SWATCHES,
  currentDomainMode,
  currentTheme,
  DEFAULT_PALETTE,
  normalizeHex,
  normalizeTheme,
  onDomainModeChange,
  type ResolvedMode,
  type Theme,
  type ThemeMode,
} from '../theme'
import { ErrorNote } from './ui'

const MODES: { value: ThemeMode; label: string }[] = [
  { value: 'default', label: 'Default' },
  { value: 'light', label: 'Light' },
  { value: 'dark', label: 'Dark' },
  { value: 'auto', label: 'Auto' },
]
const MODE_NAMES: Record<ResolvedMode, string> = { light: 'Light', dark: 'Dark', auto: 'Auto' }

/**
 * Mode (Default/Light/Dark/Auto) and hex colour picker (curated swatches + custom #RRGGBB).
 * Changes apply immediately and are cached in this browser; `onSave` persists them to the server.
 */
export function Appearance({ onSave }: { onSave?: (t: Theme) => Promise<void> }) {
  const [theme, setTheme] = useState(() => currentTheme())
  const [hexDraft, setHexDraft] = useState(() => currentTheme().color ?? '')
  const [error, setError] = useState<string | null>(null)
  const domainMode = useSyncExternalStore(onDomainModeChange, currentDomainMode, currentDomainMode)
  const saved = useRef(theme)
  const timer = useRef<number | undefined>(undefined)
  const seq = useRef(0)

  useEffect(() => () => window.clearTimeout(timer.current), [])

  function change(patch: Partial<Theme>) {
    const next = normalizeTheme({ ...theme, ...patch })
    setTheme(next)
    applyTheme(next)
    cacheTheme(next)
    if (!onSave) return
    window.clearTimeout(timer.current)
    const mine = ++seq.current
    timer.current = window.setTimeout(() => {
      onSave(next).then(
        () => {
          saved.current = next
          setError(null)
        },
        (e: unknown) => {
          if (mine !== seq.current) return
          setError(e instanceof Error ? e.message : 'Could not save the theme')
          setTheme(saved.current)
          setHexDraft(saved.current.color ?? '')
          applyTheme(saved.current)
          cacheTheme(saved.current)
        },
      )
    }, 300)
  }

  function selectColor(color: string | null) {
    const norm = normalizeHex(color)
    setHexDraft(norm ?? '')
    change({ color: norm })
  }

  function onHexInput(raw: string) {
    const trimmed = raw.trim()
    const withHash = /^[0-9a-fA-F]{6}$/.test(trimmed) ? `#${trimmed}` : trimmed
    setHexDraft(raw)
    if (trimmed === '') {
      change({ color: null })
      return
    }
    const valid = normalizeHex(withHash)
    if (valid) {
      setHexDraft(valid)
      change({ color: valid })
    }
  }

  function onHexBlur() {
    setHexDraft(theme.color ?? '')
  }

  const hexInvalid = hexDraft.trim() !== '' && normalizeHex(hexDraft.trim()) === null
  const modeHint =
    theme.mode === 'default'
      ? `Follows this domain's default (currently ${MODE_NAMES[domainMode]}).`
      : theme.mode === 'auto'
        ? "Follows your device's light or dark setting (ignores domain default)."
        : `Pinned to ${MODE_NAMES[theme.mode]} mode for this app (ignores domain default).`

  return (
    <div className="stack">
      <div className="field">
        <span className="field-label" id="mode-label">Mode</span>
        <div className="seg" role="radiogroup" aria-labelledby="mode-label">
          {MODES.map((m) => (
            <button
              key={m.value}
              type="button"
              role="radio"
              aria-checked={theme.mode === m.value}
              className={theme.mode === m.value ? 'on' : ''}
              onClick={() => change({ mode: m.value })}
            >
              {m.label}
            </button>
          ))}
        </div>
        <span className="hint">{modeHint}</span>
      </div>
      <div className="field">
        <span className="field-label" id="colour-label">Accent colour</span>
        <div className="swatches" role="group" aria-labelledby="colour-label">
          {COLOR_SWATCHES.map((s) => (
            <button
              key={s.hex}
              type="button"
              className={theme.color === s.hex ? 'swatch on' : 'swatch'}
              aria-label={`${s.label} (${s.hex})`}
              aria-pressed={theme.color === s.hex}
              title={`${s.label} (${s.hex})`}
              onClick={() => selectColor(s.hex)}
            >
              <svg width="22" height="22" viewBox="0 0 22 22" aria-hidden="true">
                <circle cx="11" cy="11" r="10" fill={s.hex} />
              </svg>
            </button>
          ))}
        </div>
        <div className="row between">
          <div className="row">
            <input
              id="custom-color"
              className="color-well"
              type="color"
              value={theme.color ?? DEFAULT_PALETTE.light['--accent']}
              onChange={(e) => selectColor(e.target.value)}
              aria-label="Pick custom colour"
            />
            <input
              id="hex-color"
              className="input mono hex-input"
              type="text"
              maxLength={7}
              spellCheck={false}
              placeholder={DEFAULT_PALETTE.light['--accent']}
              value={hexDraft}
              onChange={(e) => onHexInput(e.target.value)}
              onBlur={onHexBlur}
              aria-label="Custom #RRGGBB hex colour"
              aria-invalid={hexInvalid}
            />
          </div>
          <button type="button" className="btn small" disabled={theme.color === null} onClick={() => selectColor(null)}>
            Reset colour
          </button>
        </div>
        <span className="hint">{theme.color === null ? 'Using this app\u2019s default palette.' : `Custom colour ${theme.color}`}</span>
      </div>
      {error && <ErrorNote error={error} />}
    </div>
  )
}
