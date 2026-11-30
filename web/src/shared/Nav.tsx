// The menu shared by every page (styles in nav.css).
export type Page = 'home' | 'calculator' | 'lab' | 'evidence'

const LINKS: [Page, string, string][] = [
  ['calculator', '/calculator.html', 'Calculator'],
  ['lab', '/lab.html', 'Lab'],
  ['evidence', '/evidence.html', 'Evidence'],
]

export function Nav({ page }: { page: Page }) {
  return <nav className="qnav"><a className="logo" href="/index.html">QUO<b>MMS</b></a>
    {LINKS.map(([id, href, label]) => <a key={id} href={href} className={id === page ? 'on' : undefined}>{label}</a>)}</nav>
}
