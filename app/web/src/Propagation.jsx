// E06 / D04 : propagation sur Bluesky des domaines signalés. Comptes pseudonymisés uniquement (HMAC, D03).
// Trois vues : comptes ↔ domaines, coordination entre comptes (D02), chronologie des partages.
// Vocabulaire : « lien statistique », « piste » ; jamais « compte malveillant » ni « coordination prouvée ».
import { useEffect, useMemo, useState } from 'react'
import { lirePropagation } from './api.js'
import { neutraliser } from './commun.jsx'

const COULEURS = ['#087f8c', '#7656a5', '#b56b18', '#39784b', '#a34d72', '#3d5a99']
const GRIS = '#8a949e'
const couleur = (c) => (c == null ? GRIS : COULEURS[c % COULEURS.length])
const court = (id) => 'compte ' + (id ?? '').slice(11, 17)
const LECTURES = {
  donnees_insuffisantes: 'Données insuffisantes : aucune paire de comptes n’a assez d’URL communes pour être testée.',
  aucun_lien_significatif: 'Aucun lien significatif : des paires ont été testées, aucune ne dépasse le modèle nul après correction.',
  liens_significatifs: 'Liens statistiques observés : pistes à examiner (une actualité commune peut aussi en produire).',
}
const TYPES = { original: 'publication originale', citation: 'citation avec lien', republication: 'republication native',
  citation_sans_lien: 'citation sans lien' }
const heure = (s) => (s ? s.slice(11, 19) + ' UTC' : '—')
const cheminUrl = (u) => neutraliser((u ?? '').replace(/^https:\/\//, ''))

function Biparti({ g, fen, selection, choisir }) {
  const communaute = new Map(fen.nodes.map((n) => [n.id, n.community]))
  const comptes = [...g.biparti.comptes].sort((a, b) =>
    (communaute.get(a) ?? 99) - (communaute.get(b) ?? 99) || a.localeCompare(b))
  const domaines = g.biparti.domaines
  const h = Math.max(comptes.length, domaines.length) * 20 + 40
  const yC = new Map(comptes.map((c, i) => [c, 30 + i * 20]))
  const pasD = (h - 40) / Math.max(domaines.length, 1)
  const yD = new Map(domaines.map((d, i) => [d, 30 + pasD * (i + 0.5)]))
  const max = Math.max(1, ...g.biparti.liens.map((l) => l.partages))
  return <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Graphe biparti comptes et domaines">
    <text x="150" y="14" textAnchor="middle" fontSize="12" fontWeight="bold">Comptes pseudonymisés</text>
    <text x="600" y="14" textAnchor="middle" fontSize="12" fontWeight="bold">Domaines de la watchlist</text>
    {g.biparti.liens.map((l) => <line key={l.compte + l.domaine} x1="210" y1={yC.get(l.compte)} x2="520" y2={yD.get(l.domaine)}
      stroke={couleur(communaute.get(l.compte))} strokeOpacity={selection === l.compte ? 0.95 : 0.35}
      strokeWidth={1 + 4 * l.partages / max}><title>{court(l.compte)} → {neutraliser(l.domaine)} : {l.partages} partage(s), {l.urls} URL</title></line>)}
    {comptes.map((c) => <g key={c} role="button" tabIndex={0} onClick={() => choisir(c)}
      onKeyDown={(e) => { if (e.key === 'Enter') choisir(c) }} style={{ cursor: 'pointer' }}>
      <circle cx="210" cy={yC.get(c)} r="6" fill={couleur(communaute.get(c))} stroke={selection === c ? '#000' : 'none'} strokeWidth="2" />
      <text x="198" y={yC.get(c) + 4} textAnchor="end" fontSize="11">{court(c)}</text>
    </g>)}
    {domaines.map((d) => <g key={d}>
      <rect x="520" y={yD.get(d) - 9} width="12" height="18" fill="#182C49" />
      <text x="540" y={yD.get(d) + 4} fontSize="11">{neutraliser(d)}</text>
    </g>)}
  </svg>
}

function GrapheComptes({ fen, choisirLien, lien }) {
  const groupes = new Map()
  for (const n of fen.nodes) {
    const k = n.community ?? 'aucune'
    if (!groupes.has(k)) groupes.set(k, [])
    groupes.get(k).push(n)
  }
  const cles = [...groupes.keys()].sort((a, b) => (a === 'aucune') - (b === 'aucune') || a - b)
  const pos = new Map()
  const avecCommu = cles.filter((k) => k !== 'aucune')
  avecCommu.forEach((k, i) => {
    const cx = 380 + (avecCommu.length > 1 ? 200 * Math.cos(2 * Math.PI * i / avecCommu.length + Math.PI) : 0)
    const cy = 170 + (avecCommu.length > 1 ? 90 * Math.sin(2 * Math.PI * i / avecCommu.length + Math.PI) : 0)
    const m = groupes.get(k)
    m.forEach((n, j) => {
      const a = 2 * Math.PI * j / m.length
      const r = m.length > 1 ? 30 + 8 * m.length : 0
      pos.set(n.id, { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a), n })
    })
  })
  const sans = groupes.get('aucune') ?? []
  sans.forEach((n, j) => pos.set(n.id, { x: 30 + (j % 24) * 30, y: 350 + Math.floor(j / 24) * 26, n }))
  const h = 380 + Math.floor(Math.max(sans.length - 1, 0) / 24) * 26
  const max = Math.max(1, ...fen.edges.map((e) => e.weight ?? 0))
  return <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Graphe de coordination entre comptes">
    {sans.length > 0 && <text x="20" y="332" fontSize="11" fill={GRIS}>Comptes sans lien retenu ({sans.length})</text>}
    {fen.edges.map((e) => {
      const a = pos.get(e.source), b = pos.get(e.target)
      const actif = lien && lien.source === e.source && lien.target === e.target
      return <line key={e.source + e.target} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={actif ? '#A62D32' : couleur(a.n.community)}
        strokeOpacity={actif ? 1 : 0.6} strokeWidth={1.5 + 6 * (e.weight ?? 0) / max} style={{ cursor: 'pointer' }}
        onClick={() => choisirLien(e)}><title>{court(e.source)} ↔ {court(e.target)} : {e.contenus_synchronises} URL synchronisées / {e.urls_communes} communes</title></line>
    })}
    {[...pos.values()].map(({ x, y, n }) => <g key={n.id}>
      <circle cx={x} cy={y} r={n.community == null ? 5 : 9} fill={couleur(n.community)} />
      {n.community != null && <text x={x} y={y - 13} textAnchor="middle" fontSize="10">{court(n.id)}</text>}
      <title>{court(n.id)} · {n.community == null ? 'sans communauté' : 'communauté ' + (n.community + 1)} · degré {n.degre} · force {n.force?.toFixed(2)} · intermédiarité {n.intermediarite?.toFixed(3)}</title>
    </g>)}
  </svg>
}

function Chronologie({ g, fen, selection }) {
  const communaute = new Map(fen.nodes.map((n) => [n.id, n.community]))
  const pts = g.chronologie.filter((c) => c.t_affiche)
  if (!pts.length) return <p>Aucun partage daté.</p>
  const temps = pts.map((c) => Date.parse(c.t_affiche))
  const t0 = Math.min(...temps), t1 = Math.max(...temps)
  const premier = new Map()
  for (const c of pts) if (!premier.has(c.content_id)) premier.set(c.content_id, c.t_affiche)
  const contenus = [...premier.keys()].sort((a, b) => premier.get(a).localeCompare(premier.get(b)))
  const y = new Map(contenus.map((c, i) => [c, 24 + i * 16]))
  const x = (s) => 250 + 490 * (Date.parse(s) - t0) / Math.max(t1 - t0, 1)
  const h = contenus.length * 16 + 50
  return <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Chronologie des partages par URL">
    <text x="250" y="12" fontSize="10">{new Date(t0).toISOString().slice(0, 10)} {heure(new Date(t0).toISOString())}</text>
    <text x="740" y="12" fontSize="10" textAnchor="end">{heure(new Date(t1).toISOString())}</text>
    {contenus.map((c) => <g key={c}>
      <line x1="250" x2="740" y1={y.get(c)} y2={y.get(c)} stroke="#e3e6ea" />
      <text x="244" y={y.get(c) + 4} fontSize="10" textAnchor="end">{(u => u.length > 42 ? '…' + u.slice(-41) : u)(cheminUrl(g.contenus[c]?.url))}</text>
    </g>)}
    <text x="250" y={h - 8} fontSize="10" fill={GRIS}>● publication originale ou citation avec lien · ○ republication ou citation sans lien · × date déclarée exclue (placée à l’observation)</text>
    {pts.map((c, i) => {
      const derive = c.type_partage === 'republication' || c.type_partage === 'citation_sans_lien'
      const col = couleur(communaute.get(c.compte))
      if (c.date_exclue) return <text key={i} x={x(c.t_affiche)} y={y.get(c.content_id) + 4} textAnchor="middle" fontSize="12" fill="#A62D32">×<title>{court(c.compte)} · date déclarée exclue ({c.publie_le ?? 'absente'}), placée à l’observation {heure(c.observe_le)}</title></text>
      return <circle key={i} cx={x(c.t_affiche)} cy={y.get(c.content_id)} r={selection === c.compte ? 5 : 3.5}
        fill={derive ? 'white' : col} stroke={selection === c.compte ? '#000' : derive ? col : 'none'} strokeWidth="1.5">
        <title>{court(c.compte)} · {TYPES[c.type_partage] ?? c.type_partage} · {heure(c.publie_le)} (déclarée) · observé {heure(c.observe_le)} · lien : {c.origine_url}</title>
      </circle>
    })}
  </svg>
}

function Explication({ e, fenetre }) {
  return <div className="panneau" style={{ marginTop: 8, padding: '12px 16px' }}>
    <p><strong>{court(e.source)} ↔ {court(e.target)}</strong> — pourquoi ce lien existe (fenêtre {fenetre} s)</p>
    <p>{e.explication}</p>
    <table><thead><tr><th>URL commune</th><th>Écart observé</th><th>Dans la fenêtre</th><th>Texte identique</th></tr></thead><tbody>
      {e.contenus_communs.map((c) => <tr key={c.content_id}><td>{cheminUrl(c.url)}</td>
        <td>{c.delai_secondes.toFixed(1)} s</td><td>{c.dans_fenetre ? 'oui' : 'non'}</td><td>{c.texte_identique ? 'oui' : '—'}</td></tr>)}
    </tbody></table>
  </div>
}

export default function Propagation({ onRetour }) {
  const [g, setG] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [fenetre, setFenetre] = useState(null)
  const [vue, setVue] = useState('coordination')
  const [lien, setLien] = useState(null)
  const [compte, setCompte] = useState(null)
  useEffect(() => {
    const c = new AbortController()
    lirePropagation(c.signal).then((d) => { setG(d); setFenetre(d.fenetre_affichee) },
      (e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [])
  const fen = useMemo(() => g?.fenetres?.[fenetre], [g, fenetre])
  return <section className="page">
    <div className="page-tete"><div>
      <div className="fil">Analyse <span aria-hidden="true">›</span> <a href="#/investigations" onClick={(e) => { e.preventDefault(); onRetour() }}>Investigations</a> <span aria-hidden="true">›</span> Propagation Bluesky</div>
      <h1 className="titre-page">Propagation sur Bluesky — co-partage synchronisé (D04 → D02)</h1>
    </div></div>
    {g?.provenance === 'fictif' && <p className="msg msg-avert">Données FICTIVES (scénario de démonstration). Comptes pseudonymisés.</p>}
    <p className="msg msg-avert">Un lien est une piste statistique (modèle nul par permutations, correction BH), jamais une preuve de coordination ni de malveillance.</p>
    {erreur ? <p role="alert">{erreur}</p> : !g ? <p>Chargement…</p> : g.statut === 'non_disponible'
      ? <p>Aucun instantané de propagation disponible.</p> : <>
        <p>Watchlist : {g.watchlist.domaines.length} domaines ({g.watchlist.domaines.map(neutraliser).join(', ')})
          {g.watchlist.sans_partage.length > 0 && <> · sans partage observé : {g.watchlist.sans_partage.map(neutraliser).join(', ')}</>}</p>
        <p>Partages : {Object.entries(g.types_partage ?? {}).map(([k, v]) => `${TYPES[k] ?? k} : ${v}`).join(' · ')}.
          Seules les publications originales et les citations avec lien entrent dans les tests de coordination.</p>
        <p>{g.biparti.comptes.length} comptes · {g.chronologie.length} partages · {Object.keys(g.contenus).length} URL distinctes · horodatage : {g.horodatage === 'publie' ? 'publication déclarée' : 'observation'}</p>
        <div role="group" aria-label="Fenêtre temporelle">
          Fenêtre exploratoire :{' '}
          {Object.keys(g.fenetres).map((w) => <button key={w} aria-pressed={w === fenetre}
            style={{ fontWeight: w === fenetre ? 'bold' : 'normal' }} onClick={() => { setFenetre(w); setLien(null) }}>
            {w} s ({g.resume[w].liens} liens)</button>)}
        </div>
        {fen && <p><strong>{LECTURES[fen.lecture]}</strong> {fen.paires_testees} paires testées · {fen.edges.length} liens · {fen.communities.length} communautés.</p>}
        <div role="tablist">
          {[['biparti', 'Comptes ↔ domaines'], ['coordination', 'Coordination entre comptes'], ['chronologie', 'Chronologie']].map(([k, l]) =>
            <button key={k} role="tab" aria-selected={vue === k} style={{ fontWeight: vue === k ? 'bold' : 'normal' }} onClick={() => setVue(k)}>{l}</button>)}
        </div>
        {fen && vue === 'biparti' && <Biparti g={g} fen={fen} selection={compte} choisir={setCompte} />}
        {fen && vue === 'coordination' && <GrapheComptes fen={fen} lien={lien} choisirLien={setLien} />}
        {fen && vue === 'chronologie' && <Chronologie g={g} fen={fen} selection={compte} />}
        {vue === 'coordination' && lien && <Explication e={lien} fenetre={fenetre} />}
        {fen && fen.communities.length > 0 && <>
          <h3>Communautés (Louvain)</h3>
          <table><thead><tr><th>Communauté</th><th>Comptes</th><th>Liens internes</th><th>Densité</th><th>URL distinctes</th><th>Poids total</th></tr></thead><tbody>
            {fen.communities.map((c) => <tr key={c.id}><td><span style={{ color: couleur(c.id) }}>●</span> {c.id + 1}</td><td>{c.size}</td>
              <td>{c.liens_internes}</td><td>{c.densite?.toFixed(2)}</td><td>{c.urls_distinctes}</td><td>{c.poids_total?.toFixed(2)}</td></tr>)}
          </tbody></table></>}
        {fen && fen.edges.length > 0 && <>
          <h3>Comptes reliés : degré et centralité (descriptifs)</h3>
          <table><thead><tr><th>Compte</th><th>Communauté (taille)</th><th>Degré</th><th>Force (somme des poids)</th><th>Intermédiarité</th></tr></thead><tbody>
            {fen.nodes.filter((n) => n.degre > 0).sort((a, b) => b.force - a.force).map((n) => <tr key={n.id}>
              <td>{court(n.id)}</td><td><span style={{ color: couleur(n.community) }}>●</span> {n.community + 1} ({fen.communities[n.community]?.size})</td>
              <td>{n.degre}</td><td>{n.force?.toFixed(2)}</td><td>{n.intermediarite?.toFixed(3)}</td></tr>)}
          </tbody></table>
          <h3>Liens retenus (cliquer pour l’explication)</h3>
          <table><thead><tr><th>Comptes</th><th>URL synchronisées / communes</th><th>Délai moyen / médian</th><th>Textes identiques</th><th>Poids observé / nul</th><th>p ajustée</th></tr></thead><tbody>
            {fen.edges.map((e) => <tr key={e.source + e.target}><td><button onClick={() => { setLien(e); setVue('coordination') }}>{court(e.source)} ↔ {court(e.target)}</button></td>
              <td>{e.contenus_synchronises} / {e.urls_communes}</td><td>{e.delai_moyen_secondes?.toFixed(1)} / {e.delai_median_secondes?.toFixed(1)} s</td><td>{e.textes_identiques}</td>
              <td>{e.poids_observe?.toFixed(2)} / {e.poids_nul?.toFixed(2)}</td><td>{e.p_value_ajustee?.toPrecision(3)}</td></tr>)}
          </tbody></table></>}
        <h3>Limites</h3>
        <ul>{g.limites.map((l) => <li key={l}>{l}</li>)}</ul>
      </>}
  </section>
}
