// Onglet « Contenu et visuel » de la fiche : affiche les Evidence réelles de l'indice de contenu (B04,
// D3lta : titres du site repris d'articles de médias de référence) et de l'indice visuel (B05 : logo
// reconnu par le modèle siamois). Rien n'est recalculé ; les captures ne sont pas exposées par l'API et
// le site suspect n'est jamais ouvert ni chargé dans le navigateur.
import { Etiquette, Fictif, libelleRaison, statutAffiche, LIBELLE_STATUT_INDICE, dateLisible, decimal, neutraliser, neutraliserTexte, sansPrefixe } from './commun.jsx'

function Entete({ e }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
      <Etiquette statut={statutAffiche(e)} className="motif" libelle={`${LIBELLE_STATUT_INDICE[statutAffiche(e)] ?? e.statut}${e.raison ? ` (${libelleRaison(e)})` : ''}`} />
      <span className="mono discret" style={{ fontSize: 12 }}>{neutraliser(e.nom_hote)} · {e.version_indice} · {dateLisible(e.calcule_le)}</span>
      <Fictif oui={e.provenance.nature === 'fictif'} notes={[e.provenance.note]} />
    </div>
  )
}

function Mesure({ libelle, valeur }) {
  return <div><dt>{libelle}</dt><dd className="mono" style={{ fontSize: 12.5 }}>{valeur}</dd></div>
}

function Contenu({ e }) {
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

const aContenu = (x) => x != null && x !== '' && !(Array.isArray(x) && !x.length) && !(typeof x === 'object' && !Array.isArray(x) && !Object.keys(x).length)

function Visuel({ e }) {
  const d = e.details ?? {}
  const m = d.meilleur_siamois ?? {}
  const confirmations = d.confirmations ?? {}
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 10, paddingBottom: 14, borderBottom: '1px solid var(--bord-leger)' }}>
      <Entete e={e} />
      <p style={{ margin: 0, fontSize: 14 }}>{e.explication ? neutraliserTexte(e.explication) : '—'}</p>
      <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))', gap: 10 }}>
        {e.cible && <Mesure libelle="Marque reconnue" valeur={neutraliser(sansPrefixe(e.cible))} />}
        {e.valeur != null && <Mesure libelle="Similarité (0–1)" valeur={decimal(e.valeur)} />}
        {!e.cible && m.domaine && <Mesure libelle="Marque la plus proche" valeur={`${neutraliser(m.domaine)} (${decimal(m.similarite)})`} />}
        {m.ecart_deuxieme != null && <Mesure libelle="Écart avec la 2ᵉ marque" valeur={decimal(m.ecart_deuxieme)} />}
        {d.zones != null && <Mesure libelle="Zones de logo comparées" valeur={d.zones} />}
        {d.refs_comparees != null && <Mesure libelle="Logos de référence" valeur={d.refs_comparees} />}
      </dl>
      {Object.keys(confirmations).length > 0 && (
        <div style={{ fontSize: 13 }}><span className="discret">Confirmé par : </span>{Object.keys(confirmations).join(', ')}</div>
      )}
      {aContenu(d.avis_juge) && <div style={{ fontSize: 13 }}><span className="discret">Avis du juge : </span>{neutraliserTexte(typeof d.avis_juge === 'string' ? d.avis_juge : JSON.stringify(d.avis_juge))}</div>}
      {d.modele && <span className="mono discret" style={{ fontSize: 11.5 }}>modèle : {d.modele}</span>}
    </div>
  )
}

export default function ContenuVisuel({ evidence }) {
  const contenu = evidence.filter((e) => e.indice === 'contenu')
  const visuel = evidence.filter((e) => e.indice === 'visuel')
  return (
    <div className="grille-2" style={{ gap: 16, alignItems: 'start' }}>
      <div className="panneau">
        <div className="panneau-tete"><h2>Similarité de contenu éditorial (D3lta)</h2><span className="mono discret" style={{ fontSize: 12 }}>{contenu.length}</span></div>
        <div className="panneau-corps">
          {contenu.map((e) => <Contenu key={e.id_evidence} e={e} />)}
          {contenu.length === 0 && <div className="vide-tirets">Indice de contenu absent de cette alerte : aucun titre récupéré ni comparé. Ce n’est pas un résultat négatif.</div>}
          <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>Les médias se reprennent aussi entre eux (dépêches) : une reprise de titres se lit avec les autres indices.</p>
        </div>
      </div>
      <div className="panneau">
        <div className="panneau-tete"><h2>Ressemblance visuelle</h2><span className="mono discret" style={{ fontSize: 12 }}>{visuel.length}</span></div>
        <div className="panneau-corps">
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
            {['Domaine observé', 'Référence'].map((x) => (
              <div key={x} style={{ aspectRatio: '16/10', border: '1px dashed var(--tirets)', borderRadius: 'var(--rayon)', background: 'var(--fond)', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 4, padding: 8, textAlign: 'center' }}>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-2)' }}>{x}</span>
                <span style={{ fontSize: 12, color: 'var(--texte-3)' }}>Image non exposée par l’API</span>
              </div>
            ))}
          </div>
          {visuel.map((e) => <Visuel key={e.id_evidence} e={e} />)}
          {visuel.length === 0 && <div className="vide-tirets">Indice visuel absent de cette alerte : le module n’a produit aucun enregistrement pour ce domaine. Ce n’est pas un résultat négatif.</div>}
          <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>Eidolon n’ouvre jamais le site suspect dans votre navigateur et n’exécute aucun contenu HTML récupéré.</p>
        </div>
      </div>
    </div>
  )
}
