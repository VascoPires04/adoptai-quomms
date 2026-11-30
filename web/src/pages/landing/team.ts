// The team, for the About us section. Public links only; photos supplied by the team (web/public/team/).
export interface Member { initials: string; photo: string; name: string; education: string; role: string; linkedin: string; github: string }

export const TEAM: Member[] = [
  { initials: 'JD', photo: '/team/jules-dupont.png', name: 'Jules Dupont', education: 'MSc Quantum Information Science and Technology, TU Delft and Leiden', role: 'Ingénieur, École des Mines de Nancy', linkedin: 'https://www.linkedin.com/in/jules-dupont-0b5b9021a/', github: 'https://github.com/Jules02' },
  { initials: 'JM', photo: '/team/joao-ferreira-martins.png', name: 'João Ferreira Martins', education: 'MSc Quantum Information Science and Technology and MSc Electrical Engineering, TU Delft', role: 'ML research intern, TNO Defence, Safety and Security', linkedin: 'https://www.linkedin.com/in/joao-ferreira-martins/', github: 'https://github.com/joaomartins06' },
  { initials: 'EF', photo: '/team/eliott-flechtner.png', name: 'Eliott Flechtner', education: 'MSc Quantum, Mathematics and Computer Science, Institut Polytechnique de Paris and EPITA', role: 'Quantum networking research, Keio University', linkedin: 'https://www.linkedin.com/in/eliott-flechtner/', github: 'https://github.com/EliottFlechtner' },
  { initials: 'VP', photo: '/team/vasco-pires.png', name: 'Vasco Pires', education: 'MSc Computer Science, Instituto Superior Técnico, exchange at TU Delft', role: 'Software engineer at BNP Paribas, through Adentis', linkedin: 'https://www.linkedin.com/in/vasco-pires-6889a8289/', github: 'https://github.com/VascoPires04' },
  { initials: 'TG', photo: '/team/ties-van-griensven.png', name: 'Ties van Griensven', education: 'MSc Quantum Information Science and Technology, TU Delft', role: 'Quantum networks intern, TNO', linkedin: 'https://www.linkedin.com/in/ties-van-griensven-a8983b182/', github: 'https://github.com/tiesvg' },
  { initials: 'TV', photo: '/team/titouan-verhille.png', name: 'Titouan Verhille', education: 'Engineering degree in AI, EPITA', role: 'Research intern, AMIAD', linkedin: 'https://linkedin.com/in/titouan-verhille', github: 'https://github.com/titouv' },
]
