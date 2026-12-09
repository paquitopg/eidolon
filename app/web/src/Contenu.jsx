// Onglet « Contenu » de la fiche : affiche les Evidence réelles de l'indice de contenu (B04, D3lta : titres
// du site repris d'articles de médias de référence). Rien n'est recalculé ; le site suspect n'est jamais ouvert
// ni chargé dans le navigateur.
import { Etiquette, Fictif, libelleRaison, LIBELLE_STATUT_INDICE, dateLisible, decimal, neutraliser, neutraliserTexte, sansPrefixe } from './commun.jsx'

function Entete({ e }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
      <Etiquette statut={e.statut} className="motif" libelle={`${LIBELLE_STATUT_INDICE[e.statut] ?? e.statut}${e.raison ? ` (${libelleRaison(e)})` : ''}`} />
      <span className="mono discret" style={{ fontSize: 12 }}>{neutraliser(e.nom_hote)} · {e.version_indice} · {dateLisible(e.calcule_le)}</span>
      <Fictif oui={e.provenance.nature === 'fictif'} notes={[e.provenance.note]} />
    </div>
  )
}

function Mesure({ libelle, valeur }) {
  return <div><dt>{libelle}</dt><dd className="mono" style={{ fontSize: 12.5 }}>{valeur}</dd></div>
}

function EvidenceContenu({ e }) {
  const d = e.details ?? {}
  const paires = Array.isArray(d.paires) ? d.paires : []
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, paddingBottom: 14, borderBottom: '1px solid var(--bord-leger)' }}>
      <Entete e={e} />
      <p style={{ margin: 0, fontSize: 14 }}>{e.explication ? neutraliserTexte(e.explication) : '—'}</p>
      {(d.nb_titres != null || e.valeur != null) && (
        <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(120px,1fr))', gap: 10 }}>
          {d.nb_titres != null && <Mesure libelle="Titres lus sur le site" valeur={d.nb_titres} />}
          {d.nb_repris != null && <Mesure libelle="Titres repris" valeur={d.nb_repris} />}
          {e.valeur != null && <Mesure libelle="Valeur (part reprise)" valeur={decimal(e.valeur)} />}
          {e.cible && <Mesure libelle="Média le plus repris" valeur={neutraliser(sansPrefixe(e.cible))} />}
          {d.nb_references != null && <Mesure libelle="Articles de référence" valeur={d.nb_references} />}
        </dl>
      )}
      {paires.length > 0 && (
        <div style={{ border: '1px solid var(--bord)', borderRadius: 'var(--rayon)', overflow: 'auto' }}>
          <table className="tableau-simple">
            <thead><tr><th>Titre du site observé</th><th>Article d’origine</th><th>Type</th><th style={{ textAlign: 'right' }}>Score</th></tr></thead>
            <tbody>
              {paires.map((p, i) => (
                <tr key={i}>
                  <td style={{ fontSize: 12.5 }}>{neutraliserTexte(p.texte_site)}</td>
                  <td style={{ fontSize: 12.5 }}>{neutraliserTexte(p.titre_origine)}<div className="mono discret" style={{ fontSize: 11.5 }}>{neutraliser(p.media)}{p.publie_le ? ` · ${dateLisible(p.publie_le)}` : ''}</div></td>
                  <td style={{ fontSize: 12.5 }}>{p.type}</td>
                  <td className="mono" style={{ fontSize: 12.5, textAlign: 'right' }}>{decimal(p.score)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.nb_repris > paires.length && <p className="panneau-pied" style={{ borderRadius: 0 }}>{paires.length} paires affichées sur {d.nb_repris} (l’indice n’en conserve pas davantage).</p>}
        </div>
      )}
      {d.modele && <span className="mono discret" style={{ fontSize: 11.5 }}>modèle : {d.modele}{d.seuils ? ` · seuils : graphèmes ${decimal(d.seuils.graphemes, 2)}, sémantique ${decimal(d.seuils.semantique, 2)}` : ''}</span>}
    </div>
  )
}

export default function Contenu({ evidence }) {
  const contenu = evidence.filter((e) => e.indice === 'contenu')
  return (
    <div className="panneau">
      <div className="panneau-tete"><h2>Similarité de contenu éditorial (D3lta)</h2><span className="mono discret" style={{ fontSize: 12 }}>{contenu.length}</span></div>
      <div className="panneau-corps">
        {contenu.map((e) => <EvidenceContenu key={e.id_evidence} e={e} />)}
        {contenu.length === 0 && <div className="vide-tirets">Indice de contenu absent de cette alerte : aucun titre récupéré ni comparé. Ce n’est pas un résultat négatif.</div>}
        <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>Les médias se reprennent aussi entre eux (dépêches) : une reprise de titres se lit avec les autres indices.</p>
        <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>Eidolon n’ouvre jamais le site suspect dans votre navigateur et n’exécute aucun contenu HTML récupéré.</p>
      </div>
    </div>
  )
}
