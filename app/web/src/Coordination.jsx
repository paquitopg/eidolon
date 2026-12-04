// E06 : graphe de coordination éditoriale (D02), lu sur GET /api/coordination (instantané fictif, lecture seule).
// Les liens sont des pistes statistiques, pas des preuves de malveillance.
import { useEffect, useState } from 'react'
import { lireCoordination } from './api.js'
import { neutraliser, neutraliserTexte } from './commun.jsx'

const couleurs = ['#244A80', '#94470F', '#2E6B45', '#7A4F9A', '#A62D32']
const couleur = (n) => (n.community == null ? '#8E96A3' : couleurs[n.community % couleurs.length])

export default function Coordination({ origine }) {
  const [g, setG] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [filtre, setFiltre] = useState('tous')
  const [selection, setSelection] = useState(null)
  useEffect(() => {
    const c = new AbortController()
    lireCoordination(c.signal).then(setG, (e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [])
  const nodes = (g?.nodes ?? []).filter((n) => filtre === 'tous' || String(n.community) === filtre)
  const positions = new Map(nodes.map((n, i) => {
    const a = (2 * Math.PI * i) / Math.max(nodes.length, 1)
    return [n.id, { x: 360 + 260 * Math.cos(a), y: 210 + 145 * Math.sin(a), n }]
  }))
  const edges = (g?.edges ?? []).filter((e) => positions.has(e.source) && positions.has(e.target))
  const max = edges.reduce((m, e) => Math.max(m, e.weight ?? 0), 1)

  return (
    <div className="panneau" id="coordination" style={{ borderTop: '4px solid var(--marine)' }}>
      <div className="panneau-tete">
        <h2>Coordination éditoriale — D02 <span className="panneau-sous" style={{ display: 'inline' }}>· graphe de co-partage entre domaines</span></h2>
        {g?.provenance === 'fictif' && <span className="fictif">fictif</span>}
      </div>
      <div className="panneau-corps">
        <div className="msg msg-avert" style={{ fontSize: 13 }}>Données fictives uniquement. Les liens sont des pistes statistiques, pas des preuves de malveillance.</div>
        {origine === 'sorties' && g?.provenance === 'fictif' && (
          <div className="msg msg-erreur" role="note" style={{ fontSize: 13 }}>
            <strong>Exemple fictif, sans lien avec les données réelles affichées ailleurs.</strong> Les autres écrans montrent des sorties du
            pipeline ; aucune coordination n’a été calculée sur ces domaines (D02 n’est pas branché dans la chaîne). Ce graphe ne doit pas être lu avec eux.
          </div>
        )}
        {erreur ? <div role="alert" className="msg msg-erreur">{neutraliserTexte(erreur)}</div>
          : !g ? <p className="discret" style={{ margin: 0 }} aria-busy="true">Chargement…</p>
          : g.statut === 'non_disponible' ? <div className="vide-tirets">Aucun instantané D02 disponible.</div>
          : (
            <>
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: 16, flexWrap: 'wrap' }}>
                <span className="mono" style={{ fontSize: 13 }}>{g.nodes.length} domaines · {g.edges.length} liens · {g.communities.length} communautés</span>
                <label className="champ" style={{ marginLeft: 'auto' }}>
                  <span className="champ-libelle">Communauté</span>
                  <select className="saisie" value={filtre} onChange={(e) => { setFiltre(e.target.value); setSelection(null) }}>
                    <option value="tous">Toutes</option>
                    {g.communities.map((c) => <option key={c.id} value={String(c.id)}>Communauté {c.id + 1}</option>)}
                    <option value="null">Sans communauté</option>
                  </select>
                </label>
              </div>
              <div style={{ background: 'var(--fond)', border: '1px solid var(--bord-leger)', borderRadius: 'var(--rayon)' }}>
                <svg viewBox="0 0 720 420" width="100%" aria-label="Graphe des domaines fictifs" style={{ display: 'block' }}>
                  {edges.map((e) => {
                    const a = positions.get(e.source), b = positions.get(e.target)
                    return (
                      <line key={JSON.stringify([e.source, e.target])} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                        stroke={couleur(a.n)} strokeOpacity=".55" strokeWidth={2 + (6 * (e.weight ?? 0)) / max}
                        style={{ cursor: 'pointer' }} onClick={() => setSelection({ edge: e })}>
                        <title>{neutraliser(e.source)} — {neutraliser(e.target)}</title>
                      </line>
                    )
                  })}
                  {nodes.map((n) => {
                    const p = positions.get(n.id)
                    const sel = selection?.node?.id === n.id
                    return (
                      <g key={n.id} role="button" tabIndex={0} aria-label={neutraliser(n.id)} style={{ cursor: 'pointer' }}
                        onClick={() => setSelection({ node: n })}
                        onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSelection({ node: n }) } }}>
                        <circle cx={p.x} cy={p.y} r="13" fill={couleur(n)} stroke={sel ? '#18202B' : '#FFFFFF'} strokeWidth={sel ? 3 : 2} />
                        <text x={p.x} y={p.y + 28} textAnchor="middle" fontSize="11.5" fontFamily="IBM Plex Mono, monospace" fill="#3D4654" stroke="#F5F6F8" strokeWidth="4" strokeLinejoin="round" paintOrder="stroke">{neutraliser(n.id)}</text>
                      </g>
                    )
                  })}
                </svg>
              </div>
              {selection?.node && (
                <div className="msg msg-info" style={{ fontSize: 13 }}><strong className="mono">{neutraliser(selection.node.id)}</strong> · {selection.node.community == null ? 'Sans communauté retenue' : `Communauté ${selection.node.community + 1}`} · {selection.node.statut ?? 'observé'}</div>
              )}
              {selection?.edge && (
                <div className="msg msg-info" style={{ fontSize: 13 }}><strong className="mono">{neutraliser(selection.edge.source)} ↔ {neutraliser(selection.edge.target)}</strong> · {selection.edge.contenus_synchronises} contenus · délai moyen {selection.edge.delai_moyen_secondes?.toFixed(1)} s · p ajustée {selection.edge.p_value_ajustee?.toPrecision(3)}</div>
              )}
              <h3 style={{ margin: '4px 0 0', fontSize: 14 }}>Liens retenus</h3>
              <div style={{ border: '1px solid var(--bord)', borderRadius: 'var(--rayon)', overflow: 'auto' }}>
                <table className="tableau-simple">
                  <thead><tr><th>Domaines</th><th>Contenus</th><th>Délai moyen (s)</th><th>p ajustée</th></tr></thead>
                  <tbody>
                    {edges.map((e) => (
                      <tr key={JSON.stringify([e.source, e.target])}>
                        <td><button type="button" className="lien-bouton sans-souligne mono" style={{ fontWeight: 500 }} onClick={() => setSelection({ edge: e })}>{neutraliser(e.source)} ↔ {neutraliser(e.target)}</button></td>
                        <td className="mono">{e.contenus_synchronises}</td>
                        <td className="mono">{e.delai_moyen_secondes?.toFixed(1)}</td>
                        <td className="mono">{e.p_value_ajustee?.toPrecision(3)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
      </div>
    </div>
  )
}
