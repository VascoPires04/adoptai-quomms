// The menu shared by every page (styles in nav.css).
export type Page = 'home' | 'calculator' | 'lab' | 'evidence'

const LINKS: [Page, string, string][] = [
  ['calculator', '/calculator.html', 'Calculator'],
  ['lab', '/lab.html', 'Lab'],
  ['evidence', '/evidence.html', 'Evidence'],
]

/** sticky: the menu stays at the top while the page scrolls (landing, Evidence). */
export function Nav({ page, sticky = false }: { page: Page; sticky?: boolean }) {
  return <nav className={sticky ? 'qnav sticky' : 'qnav'}><a className="logo" href="/index.html">QUO<b>MMS</b></a>
    {LINKS.map(([id, href, label]) => <a key={id} href={href} className={id === page ? 'on' : undefined}>{label}</a>)}</nav>
}
