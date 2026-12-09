// Coque de l'application (E01) : lien d'évitement, en-tête, navigation principale, bandeau d'état, pied de page.
// Identité Eidolon, indépendante : ni bloc-marque de l'État, ni police Marianne, ni pictogramme officiel.
// Le badge « Prototype » et la mention du pied de page évitent toute confusion avec un service public.
// Le bandeau d'état lit /api/sante : provenance des données, intégrité, nombre d'enregistrements lus.
import { Logo, dateLisible, nombre, neutraliserTexte } from './commun.jsx'

const NAV = [
  ['vue', '#/', 'Vue d’ensemble'],
  ['file', '#/file', 'File d’alertes'],
  ['coordination', '#/coordination', 'Coordination'],
  ['propagation', '#/propagation', 'Propagation'],
]

// Page de navigation à laquelle se rattache une route (la fiche relève de la file).
const RUBRIQUE = { fiche: 'file' }

export function origineTexte(sante, santeErr) {
  if (!sante) return santeErr ? 'Origine inconnue' : 'Lecture en cours…'
  const r = sante.provenances?.['réel'] ?? 0, f = sante.provenances?.fictif ?? 0
  if (r && !f) return `Sorties du pipeline — données RÉELLES (${r.toLocaleString('fr-FR')} alertes)`
  if (f && !r) return `Sorties du pipeline — données FICTIVES (${f.toLocaleString('fr-FR')} alertes)`
  if (r && f) return `Sorties du pipeline — MIXTES : ${r.toLocaleString('fr-FR')} réelles, ${f.toLocaleString('fr-FR')} fictives`
  return 'Sorties du pipeline : aucune alerte (lancer make pipeline)'
}

export default function Coque({ page, sante, santeErr, analyste, saisie, onSaisie, onChercher, children }) {
  const rubrique = RUBRIQUE[page] ?? page
  const pbs = sante?.problemes ?? []
  const integrite = santeErr ? `Serveur injoignable : ${santeErr}` : pbs.length ? `${pbs.length} problème(s) de données signalé(s)` : sante ? 'Aucun problème de données signalé' : '—'
  const couleurIntegrite = santeErr ? 'var(--rouge)' : pbs.length ? 'var(--ambre)' : 'var(--texte-2)'
  return (
    <div className="app">
      <a href="#contenu" className="evitement" onClick={(e) => { e.preventDefault(); document.getElementById('contenu')?.focus() }}>Aller au contenu</a>
      <header className="entete">
        <div className="entete-haut">
          <a href="#/" className="marque" aria-label="Eidolon, prototype indépendant, retour à la vue d’ensemble">
            <Logo taille={48} trait="#182C49" accent="#A62D32" />
            <span className="marque-filet" aria-hidden="true" />
            <span>
              <span className="marque-titre">Eidolon <span className="badge-prototype">Prototype</span></span>
              <span className="marque-sous">Veille et protection de l’espace informationnel</span>
            </span>
          </a>
          <div className="entete-droite">
            <div className="entete-outils">
              {sante?.provenances?.fictif > 0 && <span className="pastille-demo">Alertes fictives présentes</span>}
              <span className="entete-analyste" title="Identifiant analyste (saisi lors d’une revue)">
                <svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true"><circle cx="8" cy="5" r="3" /><path d="M2 15c.5-3.4 3-5 6-5s5.5 1.6 6 5z" /></svg>
                <span className="mono">{analyste || 'Analyste non identifié'}</span>
              </span>
            </div>
            <form role="search" className="recherche-globale" onSubmit={(e) => { e.preventDefault(); onChercher() }}>
              <label className="sr" htmlFor="recherche-globale">Rechercher un domaine</label>
              <input id="recherche-globale" type="search" value={saisie} onChange={(e) => onSaisie(e.target.value)} placeholder="Domaine ou nom d’hôte" />
              <button type="submit">
                <svg width="16" height="16" viewBox="0 0 20 20" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><circle cx="8.5" cy="8.5" r="6" /><line x1="13" y1="13" x2="18" y2="18" /></svg>
                Rechercher
              </button>
            </form>
          </div>
        </div>
      </header>
      <nav className="nav" aria-label="Navigation principale">
        <div className="nav-liste">
          {NAV.map(([k, href, libelle]) => (
            <a key={k} href={href} aria-current={rubrique === k ? 'page' : undefined}>{libelle}</a>
          ))}
        </div>
      </nav>
      <div className="bandeau-etat" role="status" aria-live="polite">
        <div className="bandeau-etat-corps">
          <span className="etat-item">
            <span className="etat-cle">Origine</span>
            {sante && <span className="etat-carre" style={{ background: sante.provenances?.fictif ? 'var(--ambre)' : 'var(--vert)' }} />}
            <span style={{ color: 'var(--texte)' }}>{origineTexte(sante, santeErr)}</span>
          </span>
          <span className="etat-item">
            <span className="etat-cle">Intégrité</span>
            <span style={{ color: couleurIntegrite }}>{santeErr || pbs.length ? '! ' : sante ? '✓ ' : ''}{neutraliserTexte(integrite)}</span>
          </span>
          <span className="etat-item"><span className="etat-cle">Alertes lues</span><span className="mono" style={{ color: 'var(--texte)' }}>{sante ? nombre(sante.alertes) : '—'}</span></span>
          <span className="etat-item"><span className="etat-cle">Données jusqu’au</span><span style={{ color: 'var(--texte)' }}>{sante?.derniere_observation ? dateLisible(sante.derniere_observation) : '—'}</span></span>
          <span className="etat-item" style={{ marginLeft: 'auto', color: 'var(--texte-3)' }}><span className="mono" style={{ fontSize: 11.5 }}>API locale · /api</span></span>
        </div>
      </div>
      <main className="contenu" id="contenu" tabIndex={-1} style={{ outline: 'none' }}>{children}</main>
      <footer className="pied">
        <div className="pied-corps">
          <Logo taille={28} trait="#525C69" accent="#A62D32" />
          <span><strong style={{ color: 'var(--texte)' }}>Eidolon</strong> — prototype indépendant issu du hackathon « Désinformation et souveraineté démocratique ». <strong>Ce n’est pas un service officiel de l’État.</strong></span>
          <span style={{ marginLeft: 'auto', display: 'flex', gap: 'var(--e4)', flexWrap: 'wrap' }}>
            <span>Outil d’aide à la décision : aucun résultat ne constitue un verdict.</span>
          </span>
        </div>
      </footer>
    </div>
  )
}
