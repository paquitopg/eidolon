// Seul endroit qui parle à l'API (app/api/main.py). Les objets suivent le contrat T01.

async function lire(reponse) {
  let corps = null
  try {
    corps = await reponse.json()
  } catch {
    // Réponse non JSON (serveur arrêté, proxy) : on garde le code HTTP pour le message.
  }
  if (!reponse.ok) {
    const detail = corps?.detail
    const texte = Array.isArray(detail)
      ? detail.map((d) => (typeof d === 'string' ? d : d.msg ?? JSON.stringify(d))).join(' ; ')
      : detail ?? `erreur ${reponse.status}`
    throw new Error(texte)
  }
  if (corps === null) throw new Error('réponse illisible du serveur')
  return corps
}

function appeler(url, options) {
  return fetch(url, options).then(lire, (e) => {
    if (e.name === 'AbortError') throw e
    throw new Error("serveur injoignable : l'application est-elle lancée (make app) ?")
  })
}

// Les valeurs vides ne sont pas envoyées : l'API applique alors ses valeurs par défaut.
export function listerAlertes(filtres, signal) {
  const parametres = new URLSearchParams()
  for (const [cle, valeur] of Object.entries(filtres)) {
    if (valeur !== '' && valeur !== false && valeur !== null && valeur !== undefined) parametres.set(cle, valeur)
  }
  return appeler(`api/alertes?${parametres}`, { signal })
}

export const lireFiche = (id, signal) => appeler(`api/alertes/${encodeURIComponent(id)}`, { signal })

export const enregistrerRevue = (id, revue) =>
  appeler(`api/alertes/${encodeURIComponent(id)}/revue`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(revue),
  })

export const lireCoordination = (signal) => appeler('api/coordination', { signal })
// Propagation Bluesky : jeu choisi explicitement (demo fictive ou jeu réel), une fenêtre, un domaine éventuel.
export const lireJeuxPropagation = (signal) => appeler('api/propagation/jeux', { signal })
export const lireLive = (jeu, signal) => appeler(`api/propagation/live?${new URLSearchParams({ jeu })}`, { signal })
export const lirePropagation = ({ jeu, fenetre, domaine }, signal) => {
  const p = new URLSearchParams({ jeu })
  if (fenetre) p.set('fenetre', fenetre)
  if (domaine) p.set('domaine', domaine)
  return appeler(`api/propagation?${p}`, { signal })
}

// Origine des données (sorties du pipeline ou fixtures), nombre d'alertes lues et problèmes de données.
export const lireSante = (signal) => appeler('api/sante', { signal })

// Manifeste du périmètre (facultatif) : fichier statique déposé à côté du front par le lanceur de démonstration,
// un par port, décrivant les passages du pipeline servis (volumes analysés, périmètre servi, P V2). Ce n'est pas
// une route de l'API ; absent, la vue d'ensemble n'affiche rien de plus.
export const lirePerimetre = (signal) =>
  fetch(`assets/perimetre-${window.location.port || 'defaut'}.json`, { signal, cache: 'no-store' })
    .then((r) => (r.ok ? r.json() : null), () => null)
