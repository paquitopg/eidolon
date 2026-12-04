// Investigations : relations entre domaines. Intègre la vue E06 existante (Coordination.jsx, /api/coordination)
// et renvoie au graphe local d'infrastructure de chaque fiche (E05). Aucune relation n'est reconstruite ici.
import { useEffect } from 'react'
import Coordination from './Coordination.jsx'

export default function Investigations({ focusCoordination, origine }) {
  useEffect(() => {
    if (focusCoordination) document.getElementById('coordination')?.scrollIntoView({ block: 'start' })
  }, [focusCoordination])
  return (
    <section className="page">
      <div className="page-tete">
        <div>
          <div className="fil">Analyse <span aria-hidden="true">›</span> Investigations</div>
          <h1 className="titre-page">Investigations</h1>
          <p className="sous-titre">Explorer les relations entre domaines.</p>
        </div>
      </div>
      <div className="grille-2">
        <div className="panneau" style={{ borderTop: '4px solid var(--vert)', padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <span className="surtitre" style={{ color: 'var(--vert)' }}>Disponible · dans chaque fiche</span>
          <h2 style={{ fontSize: 16 }}>Graphe local d’infrastructure</h2>
          <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}>L’onglet Infrastructure d’une fiche affiche le domaine observé et ses domaines liés par l’indice B03 (champ <span className="mono">domaines_lies</span>), avec la preuve qui fonde chaque relation et une table équivalente.</p>
          <a href="#/file" style={{ fontWeight: 600, fontSize: 13.5 }}>Ouvrir la file d’alertes</a>
        </div>
        <div className="panneau" style={{ borderTop: '4px solid var(--vert)', padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <span className="surtitre" style={{ color: 'var(--vert)' }}>Disponible · données fictives</span>
          <h2 style={{ fontSize: 16 }}>Coordination éditoriale (E06, D02)</h2>
          <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}>Communautés de domaines qui partagent des contenus de façon synchronisée, comparées à un modèle nul (horodatages permutés). Instantané fictif en lecture seule : collecte réelle conditionnée par F02.</p>
          <a href="#/coordination" style={{ fontWeight: 600, fontSize: 13.5 }}>Voir le graphe de coordination</a>
        </div>
      </div>
      <div className="panneau" style={{ borderTop: '4px solid var(--vert)', padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
        <span className="surtitre" style={{ color: 'var(--vert)' }}>Disponible · données fictives</span>
        <h2 style={{ fontSize: 16 }}>Propagation sur Bluesky entre comptes (E06, D04 → D02)</h2>
        <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}>Comptes pseudonymisés qui partagent les URL des domaines signalés, co-partages synchronisés et chronologie, comparés au même modèle nul. Instantané fictif : collecte réelle conditionnée par F02.</p>
        <a href="#/propagation" style={{ fontWeight: 600, fontSize: 13.5 }}>Voir la propagation Bluesky</a>
      </div>
      <Coordination origine={origine} />
      <div className="panneau-tirets" style={{ padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 4 }}>
        <span className="surtitre">Extension future · backend requis</span>
        <span style={{ fontSize: 13.5, fontWeight: 600, color: 'var(--texte-2)' }}>Graphe d’infrastructure global</span>
        <span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>Certificats partagés et références communes à l’échelle de toutes les alertes : l’API n’expose les relations d’infrastructure que fiche par fiche. Aucun groupe n’est reconstruit dans le navigateur.</span>
      </div>
    </section>
  )
}
