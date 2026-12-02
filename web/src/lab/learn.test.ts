// Quantum "How it works" layout (page fixes 2026-12-03): no separate text section; three full-width
// explainer rows (text left, animation right); formulas in the Grover row; Further reading after the rows.
import { createElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { Learn } from './learn'

const html = renderToStaticMarkup(createElement(Learn, { id: 'quantum' }))
const at = (k: string, from = 0) => { const i = html.indexOf(k, from); expect(i, k).toBeGreaterThanOrEqual(0); return i }

describe('Quantum learn section', () => {
  it('is one full-width block, no separate text section', () => {
    expect(html).toContain('class="learn learn-full" id="how"')
    for (const gone of ['How it works', 'The idea', 'Where the numbers come from', 'What it does not tell you', 'class="lt"', 'class="lf"']) expect(html).not.toContain(gone)
  })
  it('three rows in order, text left then animation right, Further reading after them', () => {
    const rows = ['What Grover does', 'Sieving and enumeration', 'Cat qubits, as modelled in Alice &amp; Bob&#x27;s estimator']
    let last = 0
    for (const [r, id] of rows.map((r, i) => [r, ['an-grover', 'an-sieve', 'an-cat'][i]])) {
      const t = at(r, last), a = at(`id="${id}"`, t)
      expect(html.slice(t, a)).toContain('class="ax-k"')  // link line sits in the text column, before the animation
      last = a
    }
    expect(at('Further reading')).toBeGreaterThan(last)
    expect(html.match(/class="ax"/g)?.length).toBe(3)
  })
  it('the Grover row carries "Reading the result" with the formulas', () => {
    const g = html.slice(at('What Grover does'), at('Sieving and enumeration'))
    for (const s of ['Reading the result', 'sin²((2', 'sin θ = √', 'class="eqs"', 'Grover steps per search']) expect(g).toContain(s)
  })
})
