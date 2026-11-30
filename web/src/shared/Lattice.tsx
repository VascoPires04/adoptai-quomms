// The animated 3D lattice as a React component (drawing code in lattice.ts).
import { useEffect, useRef } from 'react'
import { startLattice } from './lattice'

export function Lattice({ className, id, cx, cy, scale }:
  { className?: string; id?: string; cx?: number; cy?: number; scale?: number }) {
  const ref = useRef<HTMLCanvasElement>(null)
  useEffect(() => ref.current ? startLattice(ref.current, { cx, cy, scale }) : undefined, [cx, cy, scale])
  return <canvas ref={ref} id={id} className={className} aria-hidden="true" />
}
