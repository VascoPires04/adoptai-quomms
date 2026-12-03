// Lab Quantum: the toy Grover run on top (server job `quantum`), then the lookup of precomputed rows
// (M11 sieve search, M13 enumeration search), then the Alice & Bob roadmap with both.
// The toy UI was out of the Lab for a while (git history 7184c0e); it is back, above the cards, which are unchanged.
import { useLookup } from './QuantumLookup'
import { useToy } from './QuantumToy'

export function Quantum() {
  const toy = useToy()
  const { main } = useLookup({ top: toy.top, toyLine: toy.line, side: toy.side })
  return { side: toy.side, main, server: true }
}
