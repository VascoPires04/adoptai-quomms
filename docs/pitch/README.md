# Pitch deck

`Quomms-pitch.pptx`: the deck for the Adopt AI Quantum Defense Hackathon pitch (challenge T-2).
PPTX, 16:9, 6 slides, for a 5-minute pitch and 4 minutes of Q&A. The speaker notes hold a script timed to 5:00.

| # | Slide | Jury criterion |
|---|---|---|
| 1 | Title and team, over the landing-page lattice animation (video, loops) | |
| 2 | Fighter patrol: the Lab › Link animation, Fighter A ↔ wingman (video, loops); capture risk per link; time to key on a 2.4 kbps link | Relevance to the need |
| 3 | Grover search as a verified circuit, no QRAM (GIF still to be added: right-click the placeholder › Change Picture) | Real value added by quantum |
| 4 | Attack charts: classical and quantum Core-SVP per scheme; tag search against the best classical enumeration; G6K run | Quality of execution |
| 5 | Physical qubits against the Alice & Bob roadmap 2026–2034 (a resource comparison, not a date) | Real value added by quantum |
| 6 | The platform and the live demo | Relevance and benefit |

## Where the numbers come from

- Slides 3 to 5, tag search (M6 to M10): branch `quantum-tag-search-fixes` (PR #11, open), the figures after the oracle fix and the measured re-randomisation cost. `main` still has the older ones (for example Neon fits 3 of 30 instances instead of 2).
- Slide 5, quantum sieve on cat qubits (M11): `main`, PR #13. NV sieve, QRAM at unit cost; with priced QRAM no physical estimate exists.
- Slide 4, Core-SVP bits: `results/headline.csv` and `results/frodo_security.csv`; G6K: `results/g6k_kyberlike_summary.csv`; published quantum models: `results/quantum/m5_estimator_quantum.csv`.
- Slides 2 and 6: the live platform (branch `dashboard`), default link profile: 2.4 kbps, 270 ms one-way delay.

## Before submitting

- File name required by the organisers: `<Team ID> - Quomms.pptx`.
- The videos have no sound. The mandatory demo is the live demo on slide 6.
