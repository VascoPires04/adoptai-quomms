// Lab Quantum: the inputs on the left choose the scheme, level and sieve search options. The main area starts with
// the toy Grover run (server job `quantum`, its own inputs in its card, the Alice & Bob flow shown empty until a run,
// and the page's one roadmap chart: the sieve search line always, the toy line drawn when a run finishes),
// then the answer in one line, the sieve search card (M11), the enumeration search (M13, a second
// method, folded) and assumptions and sources (folded).
import { useLookup } from './QuantumLookup'
import { useToy } from './QuantumToy'

export function Quantum() {
  const toy = useToy()
  const { side, main } = useLookup({ top: toy.top })
  return { side, main, server: true }
}
