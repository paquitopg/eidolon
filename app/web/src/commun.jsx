// Libellés, formats et petits éléments partagés par les écrans. Libellés : maquette E01 (parcours
// analyste), repris tels quels du dépôt (le scénario de démo F05 les cite). Aucun calcul de score ici :
// la comparaison lexicale sert seulement à surligner, à l'affichage, les caractères qui diffèrent.

export const FAMILLES = ['nom', 'commune_presse', 'infra', 'contenu', 'visuel']
export const DECISIONS = ['confirmé', 'à approfondir', 'écarté', 'indéterminé']

export const LIBELLE_INDICE = {
  nom: 'Ressemblance du nom',
  commune_presse: 'Commune et presse',
  infra: 'Infrastructure',
  contenu: 'Contenu (D3lta)',
  visuel: 'Ressemblance visuelle',
}
export const libelleIndice = (i) => LIBELLE_INDICE[i] ?? i
export const COURT_INDICE = { nom: 'Nom', commune_presse: 'Commune + presse', infra: 'Infra', contenu: 'Contenu', visuel: 'Visuel' }

export const LIBELLE_SOURCE = {
  afnic_quotidien: 'Afnic',
  afnic_mensuel: 'Afnic (mensuel)',
  certstream: 'CT (certstream)',
  crtsh: 'CT (crt.sh)',
}
export const libelleSource = (s) => LIBELLE_SOURCE[s] ?? s

// Statut de revue : valeurs de l'API, affichées comme dans la maquette.
export const libelleStatut = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s)

// Statut d'un indice (contrat) → libellé de la maquette. « absent » du contrat = l'indice a tourné sans rien trouver.
export const LIBELLE_STATUT_INDICE = {
  calculé: 'Calculé, positif',
  absent: 'Calculé, négatif',
  non_calculé: 'Non calculé',
  erreur: 'Erreur',
  différé: 'Différé par P',
}
// État d'affichage d'une Evidence : le statut du contrat, sauf un « non calculé » différé par la priorisation P
// (raison « filtré » et details.priorisation.differe, voir pipeline.py) affiché à part. Le contrat ne change pas.
export const estDiffere = (e) => e?.statut === 'non_calculé' && !!e?.details?.priorisation?.differe
export const statutAffiche = (e) => (estDiffere(e) ? 'différé' : e?.statut)
export const LIBELLE_RAISON = {
  filtré: 'filtré avant calcul',
  entrée_manquante: 'entrée manquante',
  entrée_invalide: 'entrée invalide',
  pas_construit: 'module non disponible',
}
// Raison d'un « non calculé » : un candidat différé par la priorisation P porte la raison « filtré » et
// details.priorisation.differe (pipeline.py) ; il n'a pas été écarté par un filtre de nom.
export const libelleRaison = (e) => (!e?.raison ? ''
  : e.raison === 'filtré' && e.details?.priorisation?.differe ? 'différé par la priorisation (P)'
  : LIBELLE_RAISON[e.raison] ?? e.raison)
export const LIBELLE_REFERENTIEL = { dom: 'Média de référence', inst: 'Institution publique' }

// Second axe S8 : familles d'indices nommées par docs/second_axe.md (b02, infra, contenu, d02).
export const LIBELLE_FAMILLE_S8 = {
  b02: 'Commune et presse (B02)', commune_presse: 'Commune et presse (B02)', infra: 'Infrastructure (B03)',
  contenu: 'Contenu (B04)', d02: 'Coordination (D02)',
}
export const libelleFamilleS8 = (f) => LIBELLE_FAMILLE_S8[f] ?? f

// Décisions de revue : boutons à l'impératif et définitions de la maquette E01 V0.6 (inchangées).
export const LIBELLE_BOUTON_DECISION = { confirmé: 'Confirmer', 'à approfondir': 'À approfondir', écarté: 'Écarter', indéterminé: 'Indéterminé' }
export const DEFINITION_DECISION = {
  confirmé: 'ingérence prouvée.',
  'à approfondir': 'action identifiée, il manque des éléments.',
  écarté: 'fausse alerte, explication légitime trouvée.',
  indéterminé: 'éléments insuffisants pour trancher.',
}

// Tons d'affichage (statuts de revue et d'indice) : couleur, fond, bordure, style de trait et glyphe.
// Le glyphe double toujours la couleur : l'information ne repose jamais sur la seule teinte.
export const TONS = {
  'à examiner': { fg: '#244A80', bg: '#E4EBF5', bd: '#C3D1E6', bs: 'solid', g: '○' },
  'sous le seuil': { fg: '#5B6472', bg: '#FFFFFF', bd: '#C9CED6', bs: 'dashed', g: '·' },
  confirmé: { fg: '#A62D32', bg: '#F9E8E8', bd: '#E5B5B7', bs: 'solid', g: '●' },
  'à approfondir': { fg: '#94470F', bg: '#FBEFE6', bd: '#EBC6A8', bs: 'solid', g: '◐' },
  écarté: { fg: '#3D4654', bg: '#ECEEF2', bd: '#C9CED6', bs: 'solid', g: '⊘' },
  indéterminé: { fg: '#3D4654', bg: '#FFFFFF', bd: '#8E96A3', bs: 'dashed', g: '◌' },
  calculé: { fg: '#A62D32', bg: '#F9E8E8', bd: '#E5B5B7', bs: 'solid', g: '+' },
  absent: { fg: '#3D4654', bg: '#ECEEF2', bd: '#C9CED6', bs: 'solid', g: '−' },
  non_calculé: { fg: '#5B6472', bg: '#FFFFFF', bd: '#8E96A3', bs: 'dashed', g: '…' },
  erreur: { fg: '#94470F', bg: '#FBEFE6', bd: '#EBC6A8', bs: 'solid', g: '!' },
  différé: { fg: '#244A80', bg: '#FFFFFF', bd: '#5F7FAE', bs: 'dotted', g: '⏸' },
  manquant: { fg: '#5B6472', bg: '#FFFFFF', bd: '#C9CED6', bs: 'dashed', g: '∅' },
}
export const ton = (t) => TONS[t] ?? TONS.manquant
export const styleTon = (t) => ({ color: t.fg, background: t.bg, borderColor: t.bd, borderStyle: t.bs })

// Domaine neutralisé (lemonde[.]fr) : affiché sans lien, impossible à ouvrir par erreur.
export const neutraliser = (domaine) => (domaine ?? '').replaceAll('.', '[.]')

// Neutralise les domaines à l'intérieur d'un texte libre (explications, identifiants, messages
// d'erreur) : seul un point entre un caractère de mot et une lettre est neutralisé (un vrai domaine,
// liberation[.]fr), jamais une fin de phrase, une décimale (0.88) ni un numéro de version (v0.8.0).
export const neutraliserTexte = (texte) => (texte ?? '').replace(/([\w-])\.(?=[a-zA-Z])/g, '$1[.]')

// La cible du contrat porte le préfixe du référentiel (dom:lemonde.fr, inst:…) : on l'enlève pour l'affichage.
export const sansPrefixe = (cible) => (cible ?? '').replace(/^[a-z]+:/, '')
export const prefixe = (cible) => ((cible ?? '').match(/^([a-z]+):/) || [])[1] || null

const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
// Dates du contrat (ISO 8601 UTC) affichées en clair, toujours en UTC pour éviter toute ambiguïté.
export function dateLisible(iso) {
  if (!iso) return '—'
  const j = Number(iso.slice(8, 10))
  const m = MOIS[Number(iso.slice(5, 7)) - 1] ?? iso.slice(5, 7)
  const heure = iso.slice(11, 16)
  return `${j} ${m} ${iso.slice(0, 4)}${heure && heure !== '00:00' ? ` · ${heure} UTC` : ''}`
}
export const dateCourte = (iso) => (iso ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : '—')
export const heure = (iso) => { const h = iso?.slice(11, 16); return h && h !== '00:00' ? `${h} UTC` : 'jour seul' }
export const nombre = (n) => (n == null ? '—' : Number(n).toLocaleString('fr-FR'))
// Points de contribution (score B06 et second axe S8) : points sur 100, tels que fournis par le
// backend (arrondis à 0,1, leur somme est l'indice ou la note). Aucun arrondi supplémentaire.
export const points = (v) => (v == null ? '—' : `${Number(v).toLocaleString('fr-FR', { maximumFractionDigits: 1 })} pts`)
export const decimal = (v, n = 3) => (v == null ? '—' : Number(v).toLocaleString('fr-FR', { maximumFractionDigits: n }))
export const nomAffiche = (ligne) => ligne.domaine_unicode ?? ligne.domaine

// Diff caractère par caractère (plus longue sous-séquence commune), pour l'affichage uniquement.
export function diff(obs, ref) {
  const n = obs.length, m = ref.length
  const t = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0))
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) t[i][j] = obs[i] === ref[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1])
  const o = [], r = []
  let i = 0, j = 0
  while (i < n && j < m) {
    if (obs[i] === ref[j]) { o.push({ c: obs[i], t: 'eq' }); r.push({ c: ref[j], t: 'eq' }); i++; j++ }
    else if (t[i + 1][j] >= t[i][j + 1]) { o.push({ c: obs[i], t: 'ajout' }); i++ }
    else { r.push({ c: ref[j], t: 'retrait' }); j++ }
  }
  while (i < n) o.push({ c: obs[i++], t: 'ajout' })
  while (j < m) r.push({ c: ref[j++], t: 'retrait' })
  return { obs: o, ref: r }
}

export function changements(obs, ref) {
  const coupe = (s) => { const k = s.lastIndexOf('.'); return k < 0 ? [s, ''] : [s.slice(0, k), s.slice(k)] }
  const [bo, eo] = coupe(obs), [br, er] = coupe(ref)
  const out = []
  if (eo !== er) out.push({ type: 'Extension', detail: `${er || '∅'} → ${eo || '∅'}` })
  if (bo !== br) {
    const d = diff(bo, br)
    const aj = d.obs.filter((x) => x.t === 'ajout').map((x) => x.c).join('')
    const re = d.ref.filter((x) => x.t === 'retrait').map((x) => x.c).join('')
    if (aj && re && aj.length === re.length && aj.length <= 2) out.push({ type: 'Substitution', detail: `« ${re} » → « ${aj} »` })
    else {
      if (aj) out.push({ type: aj.replace(/[^-]/g, '') === aj ? 'Trait d’union ajouté' : 'Insertion', detail: `« ${aj} »` })
      if (re) out.push({ type: 'Suppression', detail: `« ${re} »` })
    }
  }
  if (!out.length) out.push({ type: 'Identique', detail: 'aucune différence lexicale' })
  return out
}

// ------------------------------------------------------------------ petits composants

export function Fictif({ oui, notes }) {
  if (!oui) return null
  const titre = ['Donnée d\'exemple, pas un enregistrement réel', ...(notes ?? []).filter(Boolean)].join('\n')
  return <span className="fictif" title={titre}>fictif</span>
}

export function Etiquette({ statut, libelle, glyphe = true, className = 'etiquette', children }) {
  const t = ton(statut)
  return (
    <span className={className} style={styleTon(t)}>
      {glyphe && <span aria-hidden="true" className="glyphe">{t.g}</span>}
      {libelle ?? children}
    </span>
  )
}

export function StatutRevue({ statut }) {
  return <Etiquette statut={statut} libelle={libelleStatut(statut)} />
}

export function Problemes({ liste, titre }) {
  if (!liste?.length) return null
  return (
    <details className="msg msg-avert">
      <summary>{titre ?? `${liste.length} problème(s) de données signalé(s) par le serveur : certaines lignes ne sont pas affichées`}</summary>
      <ul>{liste.map((p, i) => <li key={i}>{neutraliserTexte(p)}</li>)}</ul>
    </details>
  )
}

// Score de priorité : chiffre et barre ; une alerte pas encore passée par le score est signalée comme telle.
export function Score({ valeur, levee, mention = true }) {
  if (valeur == null) return <span className="non-score">Pas encore scoré</span>
  const pct = Math.max(0, Math.min(100, valeur))
  return (
    <>
      <span className="score">
        <b>{Math.round(valeur)}</b>
        <span className="barre" aria-hidden="true"><span style={{ width: `${pct}%`, background: levee ? '#A62D32' : '#6F8DB8' }} /></span>
      </span>
      {mention && levee && <div className="levee-mention">▲ ALERTE LEVÉE</div>}
    </>
  )
}

export function Motifs({ motifs }) {
  if (!motifs?.length) return <span className="discret">—</span>
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
      {motifs.map((m) => {
        const t = ton(m.statut)
        const titre = m.statut === 'calculé'
          ? `${libelleIndice(m.indice)} : indice calculé`
          : `${libelleIndice(m.indice)} : ${m.statut === 'erreur' ? 'erreur de calcul' : 'non calculé'}. Ce n'est pas un résultat négatif.`
        return (
          <span key={m.indice} className="motif" title={titre} style={styleTon(t)}>
            <span aria-hidden="true" className="glyphe">{t.g}</span>
            {COURT_INDICE[m.indice] ?? m.indice}{m.statut === 'calculé' ? '' : m.statut === 'erreur' ? ' : erreur' : ' : non calculé'}
          </span>
        )
      })}
    </div>
  )
}

// Logo Eidolon (forme du prototype), en couleurs Eidolon.
export function Logo({ taille = 40, trait = '#FFFFFF', accent = '#E08A8E' }) {
  return (
    <svg width={taille} height={taille} viewBox="0 0 28 28" aria-hidden="true">
      <circle cx="14" cy="14" r="12.5" fill="none" stroke={trait} strokeWidth="1.6" />
      <circle cx="14" cy="14" r="7" fill="none" stroke={trait} strokeWidth="1.4" strokeDasharray="2.6 2.2" opacity=".8" />
      <line x1="14" y1="1.5" x2="14" y2="5" stroke={trait} strokeWidth="1.6" />
      <line x1="14" y1="23" x2="14" y2="26.5" stroke={trait} strokeWidth="1.6" />
      <line x1="1.5" y1="14" x2="5" y2="14" stroke={trait} strokeWidth="1.6" />
      <line x1="23" y1="14" x2="26.5" y2="14" stroke={trait} strokeWidth="1.6" />
      <circle cx="14" cy="14" r="2.2" fill={trait} />
      <circle cx="19.2" cy="9" r="2" fill={accent} />
    </svg>
  )
}
