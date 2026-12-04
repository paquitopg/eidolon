// E06 / D04 : propagation sur Bluesky des domaines signalés. Comptes pseudonymisés uniquement (HMAC, D03).
// Jeu choisi explicitement : démonstration FICTIVE ou jeu RÉEL (collecte validée F02) ; jamais de repli silencieux.
// Diffusion observée (comptes ↔ domaines, chronologie) et coordination statistique (comptes ↔ comptes, D02)
// sont présentées séparément. Vocabulaire : « lien statistique », « piste » ; jamais « compte malveillant ».
import { useEffect, useMemo, useState } from 'react'
import { lireJeuxPropagation, lireLive, lirePropagation } from './api.js'
import { neutraliser, neutraliserTexte } from './commun.jsx'

const COULEURS = ['#087f8c', '#7656a5', '#b56b18', '#39784b', '#a34d72', '#3d5a99', '#8a6d1f', '#2f6f8f']
const GRIS = '#8a949e'
const couleur = (c) => (c == null ? GRIS : COULEURS[c % COULEURS.length])
const court = (id) => 'compte ' + (id ?? '').slice(11, 17)
const LECTURES = {
  donnees_insuffisantes: 'Données insuffisantes : aucune paire de comptes n’a assez d’URL communes (≥ 3) pour être testée.',
  aucun_lien_significatif: 'Aucun lien significatif : des paires ont été testées, aucune ne dépasse le modèle nul après correction.',
  liens_significatifs: 'Liens statistiques observés : pistes à examiner (une actualité commune ou un relais automatique peut aussi en produire).',
}
const TYPES = { original: 'publication originale', citation: 'citation avec lien', republication: 'republication native',
  citation_sans_lien: 'citation sans lien' }
const heure = (s) => (s ? s.slice(0, 10) + ' ' + s.slice(11, 19) + ' UTC' : '—')
const cheminUrl = (u) => neutraliser((u ?? '').replace(/^https:\/\//, ''))
const nb = (x) => (x == null ? '—' : Number(x).toLocaleString('fr-FR'))

function Biparti({ g, fen, selection, choisir }) {
  const communaute = new Map(fen.nodes.map((n) => [n.id, n.community]))
  const MAX = 150
  const poids = new Map()
  for (const l of g.biparti.liens) poids.set(l.compte, (poids.get(l.compte) ?? 0) + l.partages)
  const tous = [...g.biparti.comptes].sort((a, b) =>
    (communaute.get(a) ?? 99) - (communaute.get(b) ?? 99) || (poids.get(b) ?? 0) - (poids.get(a) ?? 0) || a.localeCompare(b))
  const comptes = tous.slice(0, MAX)
  const garde = new Set(comptes)
  const domaines = g.biparti.domaines.filter((d) => g.biparti.liens.some((l) => l.domaine === d && garde.has(l.compte)))
  const h = Math.max(comptes.length * 14, domaines.length * 22) + 50
  const yC = new Map(comptes.map((c, i) => [c, 30 + i * 14]))
  const pasD = (h - 40) / Math.max(domaines.length, 1)
  const yD = new Map(domaines.map((d, i) => [d, 30 + pasD * (i + 0.5)]))
  const max = Math.max(1, ...g.biparti.liens.map((l) => l.partages))
  return <>
    {tous.length > MAX && <p className="discret">Affichage des {MAX} comptes qui partagent le plus (sur {nb(tous.length)}) ; filtrer par domaine pour voir les autres.</p>}
    <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Graphe biparti comptes et domaines">
      <text x="150" y="14" textAnchor="middle" fontSize="12" fontWeight="bold">Comptes pseudonymisés</text>
      <text x="600" y="14" textAnchor="middle" fontSize="12" fontWeight="bold">Domaines</text>
      {g.biparti.liens.filter((l) => garde.has(l.compte)).map((l) => <line key={l.compte + l.domaine} x1="210" y1={yC.get(l.compte)} x2="520" y2={yD.get(l.domaine)}
        stroke={couleur(communaute.get(l.compte))} strokeOpacity={selection === l.compte ? 0.95 : 0.3}
        strokeWidth={1 + 4 * l.partages / max}><title>{court(l.compte)} → {neutraliser(l.domaine)} : {l.partages} partage(s), {l.urls} URL</title></line>)}
      {comptes.map((c) => <g key={c} role="button" tabIndex={0} onClick={() => choisir(c)}
        onKeyDown={(e) => { if (e.key === 'Enter') choisir(c) }} style={{ cursor: 'pointer' }}>
        <circle cx="210" cy={yC.get(c)} r="4.5" fill={couleur(communaute.get(c))} stroke={selection === c ? '#000' : 'none'} strokeWidth="2" />
        <text x="200" y={yC.get(c) + 3.5} textAnchor="end" fontSize="9.5">{court(c)}</text>
      </g>)}
      {domaines.map((d) => <g key={d}>
        <rect x="520" y={yD.get(d) - 8} width="10" height="16" fill="#182C49" />
        <text x="536" y={yD.get(d) + 4} fontSize="11">{neutraliser(d)}</text>
      </g>)}
    </svg>
  </>
}

function GrapheComptes({ fen, choisirLien, lien, communaute }) {
  const groupes = new Map()
  const nodes = fen.nodes.filter((n) => communaute === 'toutes' || String(n.community) === communaute)
  const relies = nodes.filter((n) => n.community != null)
  for (const n of relies) {
    if (!groupes.has(n.community)) groupes.set(n.community, [])
    groupes.get(n.community).push(n)
  }
  const cles = [...groupes.keys()].sort((a, b) => a - b)
  const pos = new Map()
  const cols = Math.ceil(Math.sqrt(cles.length || 1))
  const cell = 720 / cols
  cles.forEach((k, i) => {
    const cx = 20 + cell * (i % cols) + cell / 2, cy = 20 + cell * 0.6 * Math.floor(i / cols) + cell * 0.3
    const m = groupes.get(k)
    m.forEach((n, j) => {
      const a = 2 * Math.PI * j / m.length, r = m.length > 1 ? Math.min(cell * 0.26, 14 + 6 * m.length) : 0
      pos.set(n.id, { x: cx + r * Math.cos(a), y: cy + r * Math.sin(a), n })
    })
  })
  const lignes = Math.ceil(cles.length / cols)
  const h = Math.max(120, 40 + cell * 0.6 * lignes)
  const edges = fen.edges.filter((e) => pos.has(e.source) && pos.has(e.target))
  const max = Math.max(1, ...edges.map((e) => e.weight ?? 0))
  const isoles = nodes.length - relies.length
  if (!relies.length) return <div className="vide-tirets">Aucun compte relié par un lien significatif dans cette fenêtre{communaute !== 'toutes' ? ' et cette communauté' : ''}. La diffusion observée reste visible dans « Comptes ↔ domaines » et « Chronologie ».</div>
  return <>
    <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Graphe de coordination entre comptes">
      {edges.map((e) => {
        const a = pos.get(e.source), b = pos.get(e.target)
        const actif = lien && lien.source === e.source && lien.target === e.target
        return <line key={e.source + e.target} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={actif ? '#A62D32' : couleur(a.n.community)}
          strokeOpacity={actif ? 1 : 0.55} strokeWidth={1.2 + 5 * (e.weight ?? 0) / max} style={{ cursor: 'pointer' }}
          onClick={() => choisirLien(e)}><title>{court(e.source)} ↔ {court(e.target)} : {e.contenus_synchronises} URL synchronisées / {e.urls_communes} communes</title></line>
      })}
      {[...pos.values()].map(({ x, y, n }) => <g key={n.id}>
        <circle cx={x} cy={y} r={4 + Math.min(6, n.degre ?? 0)} fill={couleur(n.community)} />
        <title>{court(n.id)} · communauté {n.community + 1} · degré {n.degre} · force {n.force?.toFixed(2)} · intermédiarité {n.intermediarite?.toFixed(3)}</title>
      </g>)}
    </svg>
    <p className="discret">{nb(relies.length)} comptes reliés · {nb(isoles)} comptes testés ou observés sans lien retenu (non dessinés).</p>
  </>
}

function Chronologie({ g, fen, selection }) {
  const communaute = new Map(fen.nodes.map((n) => [n.id, n.community]))
  const pts = g.chronologie.filter((c) => c.t_affiche)
  if (!pts.length) return <div className="vide-tirets">Aucun partage daté.</div>
  const temps = pts.map((c) => Date.parse(c.t_affiche))
  const t0 = Math.min(...temps), t1 = Math.max(...temps)
  const n = new Map()
  for (const c of pts) n.set(c.content_id, (n.get(c.content_id) ?? 0) + 1)
  const premier = new Map()
  for (const c of pts) if (!premier.has(c.content_id) || c.t_affiche < premier.get(c.content_id)) premier.set(c.content_id, c.t_affiche)
  const MAXL = 60
  const contenus = [...premier.keys()].sort((a, b) => (n.get(b) - n.get(a)) || premier.get(a).localeCompare(premier.get(b))).slice(0, MAXL)
    .sort((a, b) => premier.get(a).localeCompare(premier.get(b)))
  const y = new Map(contenus.map((c, i) => [c, 24 + i * 14]))
  const x = (s) => 260 + 480 * (Date.parse(s) - t0) / Math.max(t1 - t0, 1)
  const h = contenus.length * 14 + 50
  return <>
    {premier.size > MAXL && <p className="discret">Les {MAXL} URL les plus partagées (sur {nb(premier.size)}).{g.chronologie_tronquee ? ` Chronologie limitée à ${nb(g.chronologie.length)} partages sur ${nb(g.chronologie_total)}.` : ''}</p>}
    <svg viewBox={`0 0 760 ${h}`} width="100%" role="img" aria-label="Chronologie des partages par URL">
      <text x="260" y="12" fontSize="10">{heure(new Date(t0).toISOString())}</text>
      <text x="740" y="12" fontSize="10" textAnchor="end">{heure(new Date(t1).toISOString())}</text>
      {contenus.map((c) => <g key={c}>
        <line x1="260" x2="740" y1={y.get(c)} y2={y.get(c)} stroke="#e3e6ea" />
        <text x="254" y={y.get(c) + 3.5} fontSize="9.5" textAnchor="end">{(u => u.length > 44 ? '…' + u.slice(-43) : u)(cheminUrl(g.contenus[c]?.url))}</text>
      </g>)}
      {pts.filter((c) => y.has(c.content_id)).map((c, i) => {
        const derive = c.type_partage === 'republication' || c.type_partage === 'citation_sans_lien'
        const col = couleur(communaute.get(c.compte))
        if (c.date_exclue) return <text key={i} x={x(c.t_affiche)} y={y.get(c.content_id) + 4} textAnchor="middle" fontSize="11" fill="#A62D32">×<title>{court(c.compte)} · date déclarée exclue, placée à l’observation</title></text>
        return <circle key={i} cx={x(c.t_affiche)} cy={y.get(c.content_id)} r={selection === c.compte ? 4.5 : 3}
          fill={derive ? 'white' : col} stroke={selection === c.compte ? '#000' : derive ? col : 'none'} strokeWidth="1.3">
          <title>{court(c.compte)} · {TYPES[c.type_partage] ?? c.type_partage} · {heure(c.publie_le)} (déclarée) · observé {heure(c.observe_le)}</title>
        </circle>
      })}
      <text x="260" y={h - 8} fontSize="10" fill={GRIS}>● originale ou citation avec lien · ○ republication ou citation sans lien · × date déclarée exclue</text>
    </svg>
  </>
}

function Explication({ e, fenetre }) {
  return <div className="panneau" style={{ padding: '12px 16px' }}>
    <p style={{ marginTop: 0 }}><strong>{court(e.source)} ↔ {court(e.target)}</strong> — pourquoi ce lien existe (fenêtre {fenetre} s)</p>
    <p>{neutraliserTexte(e.explication)}</p>
    <table className="tableau-simple"><thead><tr><th>URL commune</th><th>Écart observé</th><th>Dans la fenêtre</th><th>Texte identique</th></tr></thead><tbody>
      {e.contenus_communs.map((c) => <tr key={c.content_id}><td>{cheminUrl(c.url)}</td>
        <td>{c.delai_secondes.toFixed(1)} s</td><td>{c.dans_fenetre ? 'oui' : 'non'}</td><td>{c.texte_identique ? 'oui' : '—'}</td></tr>)}
    </tbody></table>
  </div>
}

const ETATS_LIVE = {
  active: ['Connexion active', 'var(--vert)'], reconnexion: ['Reconnexion en cours', 'var(--ambre)'],
  interrompue: ['Connexion interrompue', 'var(--rouge)'], terminee: ['Écoute terminée', 'var(--texte-2)'],
}
const duree = (s) => (s == null ? '—' : s < 120 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`)

function EtatLive({ e, erreur, lecture }) {
  if (erreur) return <div role="alert" className="msg msg-erreur">État du direct indisponible : {neutraliserTexte(erreur)}</div>
  if (!e) return <p className="discret" aria-busy="true">Connexion au direct…</p>
  const [libelle, coul] = ETATS_LIVE[e.statut] ?? [e.statut, 'var(--texte-2)']
  return <div className="panneau" style={{ borderTop: `3px solid ${coul}` }}><div className="panneau-corps">
    <span className="surtitre" style={{ color: coul }} role="status" aria-live="polite">
      ● {libelle}{e.statut === 'interrompue' ? ` (aucune actualisation depuis ${duree(e.age_s)})` : ''}
      {lecture === 'donnees_insuffisantes' ? ' · coordination : données insuffisantes' : ''}
    </span>
    <table className="tableau-simple"><tbody>
      <tr><td>Durée d’écoute</td><td>{duree(e.duree_s)} (depuis {heure(e.debut_utc)})</td></tr>
      <tr><td>Événements reçus</td><td>{nb(e.messages_recus)} · débit moyen {nb(e.debit_moyen_msg_s)} événements/s · {nb(e.hors_perimetre)} hors périmètre, jetés immédiatement</td></tr>
      <tr><td>Partages de la watchlist</td><td>{nb(e.partages)} (dont {nb(e.partages_d02)} testables D02) · {nb(e.comptes)} comptes · {nb(e.domaines)} domaines</td></tr>
      <tr><td>Robustesse</td><td>{nb(e.reconnexions)} reconnexion(s) · {nb(e.doublons)} doublon(s) écarté(s) · {nb(e.suppressions)} suppression(s) appliquée(s)</td></tr>
      <tr><td>Dernière actualisation</td><td>{heure(e.maj_utc)} · coordination D02 calculée à {heure(e.coordination_calculee_utc)} ({nb(e.recalculs_d02)} calcul(s), au plus toutes les {nb(e.intervalle_graphe_s)} s et seulement si de nouveaux partages)</td></tr>
    </tbody></table>
  </div></div>
}

function Comparaison({ c }) {
  const w = c.actuel.fenetre_principale
  const lignes = [['Publications retrouvées', 'publications'], ['Partages retenus', 'partages'], ['Comptes pseudonymisés', 'comptes'],
    ['URL distinctes', 'url'], ['Domaines avec partage', 'domaines_avec_partage'], ['Pages interrogées', 'pages'], ['Domaines tronqués', 'tronques']]
  const fen = [['Paires testables', 'paires_testees'], ['Liens significatifs', 'liens'], ['Communautés', 'communautes']]
  return <div className="panneau"><div className="panneau-corps">
    <span className="surtitre">Avant / après authentification — mêmes domaines, même période</span>
    <table className="tableau-simple"><thead><tr><th>Indicateur</th><th>{c.reference.jeu} (sans authentification)</th><th>{c.actuel.jeu} (authentifié)</th></tr></thead><tbody>
      {lignes.map(([l, k]) => <tr key={k}><td>{l}</td><td>{nb(c.reference[k])}</td><td>{nb(c.actuel[k])}</td></tr>)}
      {fen.map(([l, k]) => <tr key={k}><td>{l} (fenêtre {w} s)</td><td>{nb(c.reference.fenetres[w]?.[k])}</td><td>{nb(c.actuel.fenetres[w]?.[k])}</td></tr>)}
    </tbody></table>
  </div></div>
}

function Contexte({ g }) {
  const j = g.infos_jeu ?? {}
  const c = j.collecte ?? {}
  const r = c.recherches
  const reel = g.provenance === 'réel'
  return <div className="panneau" style={{ borderTop: `3px solid ${reel ? 'var(--rouge)' : 'var(--ambre)'}` }}>
    <div className="panneau-corps">
      <span className="surtitre" style={{ color: reel ? 'var(--rouge)' : 'var(--ambre)' }}>{reel ? 'Données RÉELLES · collecte Bluesky validée F02' : 'Données FICTIVES · scénario de démonstration'}</span>
      <strong>{j.titre ?? 'Démonstration fictive'}</strong>
      {reel && <table className="tableau-simple"><tbody>
        <tr><td>Mode et période</td><td>{j.mode?.startsWith('searchPosts') ? `recherche historique (searchPosts${j.authentification ? ', authentifiée' : ', sans authentification'}) du ${heure(j.periode_demandee?.depuis)} au ${heure(j.periode_demandee?.jusqu_a)}` : j.mode === 'jetstream-live' ? 'écoute Jetstream en direct' : 'écoute temps réel (Jetstream)'} · collecte du {heure(c.debut_utc)} au {heure(c.fin_utc)}</td></tr>
        <tr><td>Sélection des domaines</td><td>{j.regle_selection} ({j.source_domaines})</td></tr>
        <tr><td>Volumes</td><td>{nb(c.domaines_interroges)} domaines interrogés · {nb(c.domaines_avec_partage)} avec au moins un partage · {nb(r?.publications ?? c.filtrage?.messages_recus)} publications {j.mode?.startsWith('searchPosts') ? 'retrouvées' : 'reçues'} · {nb(c.filtrage?.partages_retenus)} partages retenus · {nb(g.comptes_total)} comptes pseudonymisés · {nb(Object.keys(g.contenus).length)} URL</td></tr>
        {j.authentification && <tr><td>Authentification</td><td>{nb(j.authentification.requetes)} requêtes de lecture · {j.authentification.pages_max} pages max. par terme · session renouvelée {j.authentification.renouvellements_session} fois · référence : {j.authentification.reference}</td></tr>}
        {r && <tr><td>Couverture</td><td>{nb(r.requetes_pages)} pages interrogées · {nb(r.tronques)} domaines tronqués · {nb(r.refus)} refus d’accès (non contournés) · statuts {Object.entries(r.statuts ?? {}).map(([k, v]) => `${k} ${v}`).join(', ')}</td></tr>}
        <tr><td>Conformité</td><td>{j.reference_f02} · purge le {heure(g.expiration_utc)}</td></tr>
      </tbody></table>}
    </div>
  </div>
}

export default function Propagation({ onRetour }) {
  const [jeux, setJeux] = useState(null)
  const [jeu, setJeu] = useState('demo')
  const [fenetre, setFenetre] = useState(null)
  const [domaine, setDomaine] = useState('')
  const [communaute, setCommunaute] = useState('toutes')
  const [g, setG] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [vue, setVue] = useState('biparti')
  const [lien, setLien] = useState(null)
  const [compte, setCompte] = useState(null)
  const [etatLive, setEtatLive] = useState(null)
  const [erreurLive, setErreurLive] = useState(null)
  const estLive = !!jeux?.jeux?.find((x) => x.id === jeu)?.live
  useEffect(() => {
    const c = new AbortController()
    lireJeuxPropagation(c.signal).then(setJeux, (e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [])
  useEffect(() => {
    const c = new AbortController()
    setG(null); setErreur(null); setLien(null)
    lirePropagation({ jeu, fenetre: fenetre ?? '', domaine }, c.signal)
      .then(setG, (e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [jeu, fenetre, domaine])
  // Mode en direct : relecture toutes les 5 s (uniquement pour un jeu en direct). Rien n'est réinitialisé :
  // filtres, onglet, communauté, compte et lien sélectionnés sont conservés. L'API ne lance jamais de collecte.
  useEffect(() => {
    if (!estLive) { setEtatLive(null); setErreurLive(null); return undefined }
    let c = new AbortController()
    const rafraichir = () => {
      c.abort(); c = new AbortController()
      lireLive(jeu, c.signal).then((e) => { setEtatLive(e); setErreurLive(null) }, (e) => { if (e.name !== 'AbortError') setErreurLive(e.message) })
      lirePropagation({ jeu, fenetre: fenetre ?? '', domaine }, c.signal).then((d) => {
        setG(d)
        setLien((l) => (l ? d.graphe.edges.find((x) => x.source === l.source && x.target === l.target) ?? null : null))
      }, (e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    }
    rafraichir()
    const t = setInterval(rafraichir, 5000)
    return () => { clearInterval(t); c.abort() }
  }, [estLive, jeu, fenetre, domaine])
  const fen = g?.graphe
  const changerJeu = (v) => { setJeu(v); setFenetre(null); setDomaine(''); setCommunaute('toutes'); setCompte(null) }
  const liens = useMemo(() => (fen?.edges ?? []).filter((e) => communaute === 'toutes' ||
    fen.nodes.find((n) => n.id === e.source)?.community === Number(communaute)), [fen, communaute])
  return <section className="page">
    <div className="page-tete"><div>
      <div className="fil">Analyse <span aria-hidden="true">›</span> <a href="#/investigations" onClick={(e) => { e.preventDefault(); onRetour() }}>Investigations</a> <span aria-hidden="true">›</span> Propagation Bluesky</div>
      <h1 className="titre-page">Propagation sur Bluesky (D04 → D02)</h1>
    </div></div>
    <p className="msg msg-avert">Un lien est une piste statistique (modèle nul par permutations, correction BH), jamais une preuve de coordination ni de malveillance. Comptes pseudonymisés (HMAC) uniquement.</p>
    <div className="panneau"><div className="panneau-corps" style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 16, alignItems: 'end' }}>
      <label>Jeu de données<br /><select aria-label="Jeu de données" value={jeu} onChange={(e) => changerJeu(e.target.value)}>
        {(jeux?.jeux ?? [{ id: 'demo', titre: 'Démonstration fictive', nature: 'fictif' }]).map((j) =>
          <option key={j.id} value={j.id}>{j.nature === 'réel' ? 'RÉEL · ' : 'FICTIF · '}{j.live ? 'EN DIRECT · ' : ''}{j.titre}</option>)}
      </select></label>
      <label>Fenêtre de synchronisation<br /><select aria-label="Fenêtre" value={fenetre ?? g?.fenetre ?? ''} onChange={(e) => setFenetre(e.target.value)}>
        {Object.keys(g?.resume ?? {}).map((w) => <option key={w} value={w}>{w} s{w === g.fenetre_principale ? ' (principale, fixée avant collecte)' : ' (sensibilité, exploratoire)'} · {g.resume[w].liens} liens</option>)}
      </select></label>
      <label>Domaine<br /><select aria-label="Domaine" value={domaine} onChange={(e) => setDomaine(e.target.value)}>
        <option value="">Tous les domaines</option>
        {(g?.domaines ?? []).map((d) => <option key={d} value={d}>{neutraliser(d)}</option>)}
      </select></label>
      <label>Communauté<br /><select aria-label="Communauté" value={communaute} onChange={(e) => { setCommunaute(e.target.value); setLien(null) }}>
        <option value="toutes">Toutes</option>
        {(fen?.communities ?? []).map((c) => <option key={c.id} value={String(c.id)}>Communauté {c.id + 1} ({c.size} comptes)</option>)}
      </select></label>
      {jeux && !jeux.reel_autorise && <span className="discret">Jeux réels non autorisés sur ce serveur.</span>}
    </div></div>
    {erreur ? <div role="alert" className="msg msg-erreur">{neutraliserTexte(erreur)}</div> : !g ? <p className="discret" aria-busy="true">Chargement…</p> : <>
      {estLive && <EtatLive e={etatLive} erreur={erreurLive} lecture={fen?.lecture} />}
      <Contexte g={g} />
      {g.comparaison && <Comparaison c={g.comparaison} />}
      <h2>Diffusion observée</h2>
      <p>{nb(g.biparti.comptes.length)} comptes · {nb(g.chronologie_total)} partages · {nb(Object.keys(g.contenus).length)} URL distinctes · {Object.entries(g.types_partage ?? {}).map(([k, v]) => `${TYPES[k] ?? k} : ${nb(v)}`).join(' · ')}
        {g.watchlist?.sans_partage?.length > 0 && <> · {nb(g.watchlist.sans_partage.length)} domaines sans partage observé</>}</p>
      <h2>Coordination statistique (fenêtre {g.fenetre} s{g.fenetre === g.fenetre_principale ? ', principale' : ', analyse de sensibilité'})</h2>
      <p><strong>{LECTURES[fen.lecture]}</strong> {nb(fen.paires_testees)} paires testées · {nb(fen.edges.length)} liens · {nb(fen.communities.length)} communautés.</p>
      <div role="tablist">
        {[['biparti', 'Comptes ↔ domaines (diffusion)'], ['coordination', 'Comptes ↔ comptes (coordination)'], ['chronologie', 'Chronologie (diffusion)']].map(([k, l]) =>
          <button key={k} role="tab" aria-selected={vue === k} style={{ fontWeight: vue === k ? 'bold' : 'normal' }} onClick={() => setVue(k)}>{l}</button>)}
      </div>
      {vue === 'biparti' && <Biparti g={g} fen={fen} selection={compte} choisir={setCompte} />}
      {vue === 'coordination' && <GrapheComptes fen={fen} lien={lien} choisirLien={setLien} communaute={communaute} />}
      {vue === 'chronologie' && <Chronologie g={g} fen={fen} selection={compte} />}
      {lien && <Explication e={lien} fenetre={g.fenetre} />}
      {fen.communities.length > 0 && <>
        <h3>Communautés (Louvain)</h3>
        <table className="tableau-simple"><thead><tr><th>Communauté</th><th>Comptes</th><th>Liens internes</th><th>Densité</th><th>URL distinctes</th><th>Poids total</th></tr></thead><tbody>
          {fen.communities.map((c) => <tr key={c.id} style={{ cursor: 'pointer' }} onClick={() => { setCommunaute(String(c.id)); setVue('coordination') }}>
            <td><span style={{ color: couleur(c.id) }}>●</span> {c.id + 1}</td><td>{c.size}</td>
            <td>{c.liens_internes}</td><td>{c.densite?.toFixed(2)}</td><td>{c.urls_distinctes}</td><td>{c.poids_total?.toFixed(2)}</td></tr>)}
        </tbody></table></>}
      {liens.length > 0 && <>
        <h3>Comptes reliés : degré et centralité (descriptifs)</h3>
        <table className="tableau-simple"><thead><tr><th>Compte</th><th>Communauté</th><th>Degré</th><th>Force</th><th>Intermédiarité</th></tr></thead><tbody>
          {fen.nodes.filter((n) => n.degre > 0 && (communaute === 'toutes' || String(n.community) === communaute)).sort((a, b) => b.force - a.force).slice(0, 50).map((n) => <tr key={n.id}>
            <td>{court(n.id)}</td><td><span style={{ color: couleur(n.community) }}>●</span> {n.community + 1}</td>
            <td>{n.degre}</td><td>{n.force?.toFixed(2)}</td><td>{n.intermediarite?.toFixed(3)}</td></tr>)}
        </tbody></table>
        <h3>Liens retenus (cliquer pour l’explication)</h3>
        <table className="tableau-simple"><thead><tr><th>Comptes</th><th>URL synchronisées / communes</th><th>Délai moyen / médian</th><th>Textes identiques</th><th>Poids observé / nul</th><th>p ajustée</th></tr></thead><tbody>
          {liens.slice(0, 200).map((e) => <tr key={e.source + e.target}><td><button onClick={() => { setLien(e); setVue('coordination') }}>{court(e.source)} ↔ {court(e.target)}</button></td>
            <td>{e.contenus_synchronises} / {e.urls_communes}</td><td>{e.delai_moyen_secondes?.toFixed(1)} / {e.delai_median_secondes?.toFixed(1)} s</td><td>{e.textes_identiques}</td>
            <td>{e.poids_observe?.toFixed(2)} / {e.poids_nul?.toFixed(2)}</td><td>{e.p_value_ajustee?.toPrecision(3)}</td></tr>)}
        </tbody></table></>}
      <h3>Limites</h3>
      <ul>{[...(g.infos_jeu?.limites_collecte ?? []), ...g.limites].filter((l, i, t) => t.indexOf(l) === i).map((l) => <li key={l}>{l}</li>)}</ul>
    </>}
  </section>
}
