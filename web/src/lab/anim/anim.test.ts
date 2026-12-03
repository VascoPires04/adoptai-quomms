// Checks for the three explainer animations (brief D4; storyboards in docs/context/lab-explainers.md).
// The shell is mocked to capture each animation's props, so every frame can be drawn without a browser.
import { createElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it, vi } from 'vitest'
import type { ShellProps } from './Shell'

const captured: ShellProps[] = []
vi.mock('./Shell', async (orig) => {
  const real = await orig<typeof import('./Shell')>()
  return { ...real, Shell: (p: ShellProps) => { captured.push(p); return null } }
})
const { GroverAnim } = await import('./GroverAnim')
const { SieveEnumAnim } = await import('./SieveEnumAnim')
const { CatQubitAnim } = await import('./CatQubitAnim')

function props(c: () => ReactNode): ShellProps {
  captured.length = 0
  renderToStaticMarkup(createElement(c))
  expect(captured.length).toBe(1)
  return captured[0]
}
const text = (n: ReactNode) => renderToStaticMarkup(createElement('div', null, n)).replace(/<[^>]+>/g, '').replace(/&#x27;/g, "'").replace(/&amp;/g, '&')
const sceneText = (p: ShellProps, t: number, k: number) =>
  renderToStaticMarkup(createElement('svg', null, p.render(t, k))).match(/<text[^>]*>(.*?)<\/text>/g)?.map((s) => s.replace(/<[^>]+>/g, '')).join(' ') ?? ''

const CASES: [string, () => ReactNode, string, string[], Record<number, string>, RegExp][] = [
  ['Grover', GroverAnim, 'an-grover', [
    'We look for one marked box in a long row.',
    'A classical search opens the boxes one by one.',
    'Grover looks at every box at once, all with the same weight.',
    'First, the marked box gets flagged.',
    'Then weight moves towards the flagged box.',
    'Flag and move together make one Grover step.',
    'Too many steps make it worse. The count must be right.',
    'Measure: the marked box comes out.',
  ], { 5: 'Grover steps per search', 6: 'Grover steps per search', 7: 'Grover steps per search' }, /\d/],
  ['Sieve', SieveEnumAnim, 'an-sieve', [
    'The attack improves the basis one block at a time.',
    'Each block needs one short vector.',
    'A sieve starts with a long list of vectors.',
    'Subtracting two close vectors gives a shorter one.',
    'Finding the partner is a search. Grover does it.',
    'Hashing puts close vectors in the same bucket. Grover searches less.',
    'Pass after pass, the list holds shorter vectors.',
    'Enumeration walks a tree instead. It has its own section.',
  ], { 2: 'the sieve search card', 3: 'the sieve search card', 4: 'Grover steps per search', 5: 'the hashing bars', 6: 'the sieve search card', 7: 'the enumeration search section' }, /\d/],
  ['Cat', CatQubitAnim, 'an-cat', [
    'A cat qubit stores 0 and 1 as two opposite states.',
    'A constant drive holds it in these two states.',
    'Bigger cats rarely flip between 0 and 1.',
    'The other kind of error, a phase flip, still happens.',
    'Checks between neighbours catch phase flips.',
    'A longer line protects better, and grows in one direction only.',
    'One line is one logical qubit. Factories feed the Toffoli gates.',
    'Every dot is one cat qubit. Their total is the Physical qubits figure on this page.',
  ], { 6: 'Physical qubits', 7: 'Physical qubits' }, /[2-9]|\d\d/],
]

describe.each(CASES)('%s animation', (_n, comp, id, captions, fields, forbidden) => {
  it('eight steps, captions and links as in the storyboard', () => {
    const p = props(comp)
    expect(p.id).toBe(id)
    expect(p.steps.map((s) => text(s.caption))).toEqual(captions)
    p.steps.forEach((s, k) => expect(s.field).toBe(fields[k]))
    const at = p.steps.map((s) => s.at)
    expect(at[0]).toBe(0)
    for (let i = 1; i < at.length; i++) expect(at[i]).toBeGreaterThan(at[i - 1])
    expect(p.end).toBeGreaterThan(at[at.length - 1])
  })

  it('every frame draws, with no numbers in the scene', () => {
    const p = props(comp)
    for (let i = 0; i <= 120; i++) {
      const t = (p.end * i) / 120
      let k = 0; p.steps.forEach((s, j) => { if (t >= s.at) k = j })
      const words = sceneText(p, t, k)
      expect(words, `t = ${t}`).not.toMatch(forbidden)
    }
  })

  it('has a still caption for reduced motion', () => {
    expect(text(props(comp).still).length).toBeGreaterThan(40)
  })
})

describe('shell', () => {
  afterEach(() => { vi.unstubAllGlobals() })
  it('reduced motion: still frame, still caption, no play or speed', async () => {
    vi.stubGlobal('window', { matchMedia: () => ({ matches: true, addEventListener() {}, removeEventListener() {} }) })
    const { Shell } = await vi.importActual<typeof import('./Shell')>('./Shell')
    const html = renderToStaticMarkup(createElement(Shell, {
      id: 'x', title: 'T', end: 4, still: 'STILL CAPTION',
      steps: [{ at: 0, caption: 'first' }, { at: 2, caption: 'second', field: 'F' }],
      render: (t: number) => createElement('text', null, t === 4 ? 'END FRAME' : 'other'),
    }))
    expect(html).toContain('STILL CAPTION')
    expect(html).toContain('END FRAME')
    expect(html).toContain('Still frame')
    expect(html).not.toContain('an-play')
    expect(html).not.toContain('an-spd')
  })
  it('normal motion: step 1 caption, clock, play and reset', async () => {
    const { Shell } = await vi.importActual<typeof import('./Shell')>('./Shell')
    const html = renderToStaticMarkup(createElement(Shell, {
      id: 'x', title: 'T', end: 4, still: 'S',
      steps: [{ at: 0, caption: 'first' }, { at: 2, caption: 'second', field: 'F' }],
      render: () => null,
    }))
    for (const s of ['first', 'Step 1 of 2', 'an-play', 'an-rs', 'an-spd', 'Illustration', 'aria-live="polite"']) expect(html).toContain(s)
  })
})
