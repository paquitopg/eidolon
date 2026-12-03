// Petits éléments et libellés partagés par les écrans. Libellés : maquette E01 (parcours analyste).

export const LIBELLE_INDICE = {
  nom: 'Ressemblance du nom',
  commune_presse: 'Commune et presse',
  infra: 'Infrastructure',
  contenu: 'Contenu (D3lta)',
  visuel: 'Ressemblance visuelle',
}
export const libelleIndice = (i) => LIBELLE_INDICE[i] ?? i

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
}

// Domaine neutralisé (lemonde[.]fr) : affiché sans lien, impossible à ouvrir par erreur.
export const neutraliser = (domaine) => (domaine ?? '').replaceAll('.', '[.]')

// Neutralise les domaines à l'intérieur d'un texte libre (explications, identifiants, messages
// d'erreur) : seul un point entre un caractère de mot et une lettre est neutralisé (un vrai domaine,
// liberation[.]fr), jamais une fin de phrase, une décimale (0.88) ni un numéro de version (v0.8.0).
export const neutraliserTexte = (texte) => (texte ?? '').replace(/([\w-])\.(?=[a-zA-Z])/g, '$1[.]')

// La cible du contrat porte le préfixe du référentiel (dom:lemonde.fr, inst:…) : on l'enlève pour l'affichage.
export const sansPrefixe = (cible) => cible.replace(/^[a-z]+:/, '')

const MOIS = ['janv.', 'févr.', 'mars', 'avr.', 'mai', 'juin', 'juil.', 'août', 'sept.', 'oct.', 'nov.', 'déc.']
// Dates du contrat (ISO 8601 UTC) affichées en clair, toujours en UTC pour éviter toute ambiguïté.
export function dateLisible(iso) {
  if (!iso) return '—'
  const j = Number(iso.slice(8, 10))
  const m = MOIS[Number(iso.slice(5, 7)) - 1] ?? iso.slice(5, 7)
  const heure = iso.slice(11, 16)
  return `${j} ${m} ${iso.slice(0, 4)}${heure && heure !== '00:00' ? ` ${heure} UTC` : ''}`
}

export function Fictif({ oui, notes }) {
  if (!oui) return null
  const titre = ['Donnée d\'exemple, pas un enregistrement réel', ...(notes ?? [])].join('\n')
  return <span className="badge fictif" title={titre}>fictif</span>
}

export function Problemes({ liste }) {
  if (!liste?.length) return null
  return (
    <details className="problemes">
      <summary>{liste.length} problème(s) de données : certaines lignes ne sont pas affichées</summary>
      <ul>{liste.map((p, i) => <li key={i}>{p}</li>)}</ul>
    </details>
  )
}

export const nomAffiche = (ligne) => ligne.domaine_unicode ?? ligne.domaine
