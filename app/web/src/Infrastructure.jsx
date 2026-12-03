// E05 : vue infrastructure d'un domaine, dans la fiche. Sépare ce qui est observé (journaux de certificats,
// liste Afnic), documenté (sources tierces : non branchées) et inféré (groupes calculés par l'indice B03).
// L'interface ne calcule rien : elle relit les observations du candidat et les détails de l'Evidence « infra ».
import { Etiquette, libelleRaison, statutAffiche, LIBELLE_STATUT_INDICE, dateCourte, dateLisible, libelleSource, neutraliser, neutraliserTexte } from './commun.jsx'

const DOCUMENTE = ['Bureau d’enregistrement', 'Date d’enregistrement', 'Enregistrements DNS', 'Serveurs de noms', 'Adresses IP', 'ASN', 'Hébergeur']

function Marqueur({ type }) {
  const s = {
    OBSERVÉ: { color: 'var(--blanc)', background: 'var(--marine)', border: '1px solid var(--marine)' },
    DOCUMENTÉ: { color: 'var(--bleu)', border: '1px solid var(--bleu)' },
    INFÉRÉ: { color: 'var(--ambre)', border: '1px dashed var(--ambre)' },
  }[type]
  return <span className="marqueur-origine" style={s}>{type}</span>
}

function preuvesLisibles(infra, domainesLies) {
  const out = []
  for (const p of infra?.details?.preuves ?? []) {
    const doms = Object.entries(p.vus ?? {}).map(([d, v]) => `${neutraliser(d)} (${dateCourte(v)})`).join(', ')
    if (p.fait === 'certificat_partage') out.push({ type: 'Certificat partagé', detail: `Série ${p.serie}${p.emetteur ? `, ${p.emetteur}` : ''}`, doms })
    else if (p.fait === 'meme_etiquette') {
      const rafale = p.ecart_minimal_minutes != null && p.ecart_minimal_minutes <= 60
      out.push({ type: 'Même nom sur d’autres extensions', detail: `« ${p.etiquette} »${p.ecart_minimal_minutes != null ? ` · écart minimal ${p.ecart_minimal_minutes} min${rafale ? ' (rafale)' : ''}` : ''}`, doms })
    } else out.push({ type: p.fait, detail: '', doms })
  }
  if (infra?.details?.shared_certificate && !out.length) out.push({ type: 'Certificat partagé', detail: `Série ${infra.details.shared_certificate}`, doms: domainesLies.map((l) => neutraliser(l.domaine)).join(', ') })
  return out
}

export default function Infrastructure({ candidat, evidence, domainesLies, domaine, onNaviguer }) {
  const infra = evidence.find((e) => e.indice === 'infra')
  const preuves = preuvesLisibles(infra, domainesLies)
  // Un certificat (émetteur + série) peut couvrir plusieurs noms d'hôte : une ligne par certificat.
  const certs = new Map()
  for (const o of candidat?.observations ?? []) {
    if (!o.certificat?.serie) continue
    const k = `${o.certificat.emetteur}|${o.certificat.serie}`
    const l = certs.get(k) ?? { ...o.certificat, noms: new Set(), vu: o.observe_le }
    l.noms.add(o.nom_hote)
    if (o.observe_le < l.vu) l.vu = o.observe_le
    certs.set(k, l)
  }
  const n = domainesLies.length
  const noeuds = domainesLies.map((l, i) => {
    const ang = n === 1 ? 0 : -Math.PI / 2 + (2 * Math.PI * i) / n
    return { l, x: 50 + 34 * Math.cos(ang), y: 50 + 36 * Math.sin(ang) }
  })
  const lienType = preuves[0]?.type ?? 'Lien d’infrastructure'

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <div className="panneau">
        <div className="panneau-tete" style={{ justifyContent: 'flex-start' }}><Marqueur type="OBSERVÉ" /><h2>Vu par Eidolon dans les flux collectés</h2></div>
        {!candidat ? <div className="msg msg-erreur" style={{ margin: 16 }}>Candidat introuvable dans les données.</div>
          : certs.size > 0 ? (
            <table className="tableau-simple">
              <thead><tr><th style={{ paddingLeft: 18 }}>Autorité de certification</th><th>Numéro de série</th><th>Valide dès</th><th>Noms couverts</th><th>Vu le</th></tr></thead>
              <tbody>
                {[...certs.values()].map((c) => (
                  <tr key={`${c.emetteur}|${c.serie}`}>
                    <td className="mono" style={{ paddingLeft: 18, fontSize: 12 }}>{c.emetteur ?? '—'}</td>
                    <td className="mono" style={{ fontSize: 12, wordBreak: 'break-all' }}>{c.serie}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{dateLisible(c.valide_des)}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{[...c.noms].map(neutraliser).join(', ')}</td>
                    <td className="mono" style={{ fontSize: 12 }}>{dateLisible(c.vu)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : <p style={{ margin: 0, padding: 'var(--e4)', fontSize: 13.5, color: 'var(--texte-3)' }}>Aucun certificat observé pour ce domaine.</p>}
        {candidat && <p className="panneau-pied">Sources : {[...new Set(candidat.observations.map((o) => libelleSource(o.source)))].join(', ')}.</p>}
      </div>

      <div className="panneau">
        <div className="panneau-tete" style={{ justifyContent: 'flex-start' }}>
          <Marqueur type="DOCUMENTÉ" /><h2>Déclaré par une source tierce</h2>
          <span style={{ marginLeft: 'auto', fontSize: 12.5, color: 'var(--texte-3)' }}>Pas de RDAP ni de DNS dans cette version</span>
        </div>
        <div style={{ padding: 'var(--e4)', display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(130px,1fr))', gap: 8 }}>
          {DOCUMENTE.map((d) => (
            <div key={d} style={{ border: '1px dashed var(--tirets)', borderRadius: 0, padding: '8px 10px' }}>
              <div style={{ fontSize: 12, color: 'var(--texte-2)', fontWeight: 600 }}>{d}</div>
              <div style={{ fontSize: 12, color: 'var(--texte-3)' }}>Données non collectées</div>
            </div>
          ))}
        </div>
      </div>

      <div className="panneau">
        <div className="panneau-tete" style={{ justifyContent: 'flex-start' }}>
          <Marqueur type="INFÉRÉ" /><h2>Calculé par l’indice d’infrastructure — hypothèse à vérifier</h2>
          {infra && <span style={{ marginLeft: 'auto' }}><Etiquette statut={statutAffiche(infra)} className="motif" libelle={`${LIBELLE_STATUT_INDICE[statutAffiche(infra)] ?? infra.statut}${infra.raison ? ` (${libelleRaison(infra)})` : ''}`} /></span>}
        </div>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) minmax(0,1fr)' }}>
          <div style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 10, borderRight: '1px solid var(--bord-leger)' }}>
            {!infra && <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-3)' }}>Indice d’infrastructure absent de cette alerte. Aucune relation ne peut être inférée.</p>}
            {infra && <p style={{ margin: 0, fontSize: 14 }}>{infra.explication ? neutraliserTexte(infra.explication) : infra.statut === 'absent' ? 'Aucun lien trouvé.' : 'Non calculé.'}</p>}
            {infra && (infra.statut === 'non_calculé' || infra.statut === 'erreur') && <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>L’indice n’a pas abouti : ce n’est pas un résultat négatif.</p>}
            {preuves.map((p, i) => (
              <div key={i} style={{ border: '1px solid var(--bord)', borderRadius: 0, padding: 'var(--e2) var(--e3)', display: 'flex', flexDirection: 'column', gap: 3 }}>
                <span style={{ fontSize: 13, fontWeight: 600, color: 'var(--bleu)' }}>{p.type}</span>
                {p.detail && <span className="mono" style={{ fontSize: 12, color: 'var(--texte-2)' }}>{p.detail}</span>}
                {p.doms && <span className="mono" style={{ fontSize: 12.5 }}>{p.doms}</span>}
              </div>
            ))}
            {infra?.details?.certificats_mutualises > 0 && <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>{infra.details.certificats_mutualises} certificat(s) d’hébergeur partagé(s) par de nombreux domaines : ignoré(s).</p>}
            {n > 0 && (
              <table className="tableau-simple" style={{ marginTop: 4 }}>
                <caption style={{ textAlign: 'left', fontSize: 12, fontWeight: 600, color: 'var(--texte-3)', paddingBottom: 6 }}>Domaines liés ({infra?.details?.nb_lies ?? n}) — représentation tabulaire du graphe</caption>
                <thead><tr><th>Domaine</th><th>Relation</th><th style={{ textAlign: 'right' }}>Fiche</th></tr></thead>
                <tbody>
                  {domainesLies.map((l) => (
                    <tr key={l.id_candidat}>
                      <td className="mono" style={{ fontSize: 12.5 }}>{neutraliser(l.domaine)}</td>
                      <td style={{ fontSize: 12.5 }}>{lienType} (inféré)</td>
                      <td style={{ textAlign: 'right' }}>{l.id_alerte ? <button type="button" className="lien-bouton sans-souligne" onClick={() => onNaviguer(l.id_alerte)}>Ouvrir sa fiche ›</button> : <span className="discret" style={{ fontSize: 12 }}>pas d’alerte</span>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
          <div style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-3)' }}>Graphe local des relations</div>
            {n > 0 ? (
              <>
                <div className="graphe-local" role="img" aria-label="Graphe : le domaine observé et ses domaines liés par l’infrastructure">
                  <svg width="100%" height="100%" viewBox="0 0 100 100" preserveAspectRatio="none" style={{ position: 'absolute', inset: 0 }} aria-hidden="true">
                    {noeuds.map(({ l, x, y }) => <line key={l.id_candidat} x1="50" y1="50" x2={x} y2={y} stroke="#94470F" strokeWidth="0.5" strokeDasharray="1.5 1.2" vectorEffect="non-scaling-stroke" />)}
                  </svg>
                  <div className="noeud noeud-central" style={{ left: '50%', top: '50%' }}>{domaine}</div>
                  {noeuds.map(({ l, x, y }) => (
                    <button key={l.id_candidat} type="button" className="noeud" style={{ left: `${x}%`, top: `${y}%` }} disabled={!l.id_alerte}
                      title={l.id_alerte ? 'Ouvrir sa fiche' : 'Pas d’alerte pour ce domaine'} onClick={() => l.id_alerte && onNaviguer(l.id_alerte)}>
                      {neutraliser(l.domaine)}
                    </button>
                  ))}
                </div>
                <div className="legende" style={{ fontSize: 12, gap: 14 }}>
                  <span><span style={{ width: 12, height: 12, background: 'var(--marine)', borderRadius: 0 }} />Domaine observé</span>
                  <span><span style={{ width: 12, height: 12, border: '1px solid var(--bleu)', background: 'var(--blanc)', borderRadius: 0 }} />Domaine lié (cliquable si une alerte existe)</span>
                  <span><span style={{ width: 18, borderTop: '1px dashed var(--ambre)' }} />Relation inférée</span>
                </div>
              </>
            ) : (
              <div style={{ height: 160, display: 'flex', alignItems: 'center', justifyContent: 'center', border: '1px dashed var(--tirets)', borderRadius: 'var(--rayon)', color: 'var(--texte-3)', fontSize: 13, textAlign: 'center', padding: 16 }}>
                Aucune relation fournie par le backend (champ domaines_lies vide). Aucun nœud n’est inventé.
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
