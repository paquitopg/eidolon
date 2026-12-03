import { useEffect, useState } from 'react'
import { lireCoordination } from './api.js'
import { neutraliser } from './commun.jsx'

const couleurs = ['#087f8c', '#7656a5', '#b56b18', '#39784b', '#a34d72']
const couleur = n => n.community == null ? '#78838d' : couleurs[n.community % couleurs.length]

export default function Coordination({ onRetour }) {
  const [g, setG] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [filtre, setFiltre] = useState('tous')
  const [selection, setSelection] = useState(null)
  useEffect(() => {
    const c = new AbortController()
    lireCoordination(c.signal).then(setG, e => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [])
  const nodes = (g?.nodes ?? []).filter(n => filtre === 'tous' || String(n.community) === filtre)
  const positions = new Map(nodes.map((n,i) => {
    const a = 2*Math.PI*i/Math.max(nodes.length,1)
    return [n.id,{x:360+260*Math.cos(a),y:210+145*Math.sin(a),n}]
  }))
  const edges = (g?.edges ?? []).filter(e => positions.has(e.source) && positions.has(e.target))
  const max = edges.reduce((m,e) => Math.max(m,e.weight ?? 0),1)
  return <section>
    <button onClick={onRetour}>← File d’alertes</button>
    <h2>Coordination éditoriale — D02</h2>
    <p className="bandeau">Données fictives uniquement. Les liens sont des pistes statistiques, pas des preuves de malveillance.</p>
    {erreur ? <p role="alert">{erreur}</p> : !g ? <p>Chargement…</p> :
      g.statut === 'non_disponible' ? <p>Aucun instantané D02 disponible.</p> : <>
        <p>{g.nodes.length} domaines · {g.edges.length} liens · {g.communities.length} communautés</p>
        <label>Communauté <select value={filtre} onChange={e => {setFiltre(e.target.value);setSelection(null)}}>
          <option value="tous">Toutes</option>
          {g.communities.map(c => <option key={c.id} value={String(c.id)}>Communauté {c.id+1}</option>)}
          <option value="null">Sans communauté</option>
        </select></label>
        <svg viewBox="0 0 720 420" width="100%" aria-label="Graphe des domaines fictifs">
          {edges.map(e => {const a=positions.get(e.source),b=positions.get(e.target);return <line
            key={JSON.stringify([e.source,e.target])} x1={a.x} y1={a.y} x2={b.x} y2={b.y}
            stroke={couleur(a.n)} strokeOpacity=".65" strokeWidth={2+6*(e.weight??0)/max}
            style={{cursor:'pointer'}} onClick={()=>setSelection({edge:e})}><title>{neutraliser(e.source)} — {neutraliser(e.target)}</title></line>})}
          {nodes.map(n=>{const p=positions.get(n.id);return <g key={n.id} role="button" tabIndex={0}
            aria-label={neutraliser(n.id)} onClick={()=>setSelection({node:n})}
            onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();setSelection({node:n})}}}
            style={{cursor:'pointer'}}>
            <circle cx={p.x} cy={p.y} r="15" fill={couleur(n)} stroke={selection?.node?.id===n.id?'currentColor':'none'} strokeWidth="3"/>
            <text x={p.x} y={p.y+29} textAnchor="middle" fontSize="12" fill="currentColor">{neutraliser(n.id)}</text>
          </g>})}
        </svg>
        {selection?.node && <p><strong>{neutraliser(selection.node.id)}</strong> · {selection.node.community==null?'Sans communauté retenue':'Communauté '+(selection.node.community+1)} · {selection.node.statut??'observé'}</p>}
        {selection?.edge && <p><strong>{neutraliser(selection.edge.source)} ↔ {neutraliser(selection.edge.target)}</strong> · {selection.edge.contenus_synchronises} contenus · délai moyen {selection.edge.delai_moyen_secondes?.toFixed(1)} s · p ajustée {selection.edge.p_value_ajustee?.toPrecision(3)}</p>}
        <h3>Liens retenus</h3>
        <table><thead><tr><th>Domaines</th><th>Contenus</th><th>Délai moyen (s)</th><th>p ajustée</th></tr></thead><tbody>
          {edges.map(e=><tr key={JSON.stringify([e.source,e.target])}><td><button onClick={()=>setSelection({edge:e})}>{neutraliser(e.source)} ↔ {neutraliser(e.target)}</button></td><td>{e.contenus_synchronises}</td><td>{e.delai_moyen_secondes?.toFixed(1)}</td><td>{e.p_value_ajustee?.toPrecision(3)}</td></tr>)}
        </tbody></table>
      </>}
  </section>
}
