// Interface analyste : file d'alertes (E03) et fiche domaine (E04).
// Vocabulaire : « indice », « piste ». Jamais « faux média » ni « verdict ».
// La fiche ouverte est dans l'adresse (#/alerte/<id>) : bouton Retour du navigateur et lien partageable.
import { useEffect, useState } from 'react'
import File, { FILTRES_INITIAUX } from './File.jsx'
import Fiche from './Fiche.jsx'
import Coordination from './Coordination.jsx'

const PREFIXE = '#/alerte/'

function alerteDansAdresse() {
  const h = window.location.hash
  if (!h.startsWith(PREFIXE)) return null
  try {
    return decodeURIComponent(h.slice(PREFIXE.length)) || null
  } catch {
    return null // adresse mal formée : on revient à la file
  }
}

export default function App() {
  const [coordination, setCoordination] = useState(() => window.location.hash === '#/coordination')
  const [ouverte, setOuverte] = useState(alerteDansAdresse)
  // Les filtres vivent ici pour être retrouvés intacts en revenant de la fiche.
  const [filtres, setFiltres] = useState(FILTRES_INITIAUX)
  // Ids de la page de file actuellement chargée, dans leur ordre d'affichage, et la pagination
  // qui va avec : sert au précédent/suivant de la fiche, sans refaire d'appel à l'API. Reste à
  // sa valeur initiale si on arrive directement sur une fiche par son adresse (jamais passé par
  // la file) : précédent/suivant sont alors désactivés, avec un message qui l'explique.
  const [idsPage, setIdsPage] = useState([])
  const [pageInfo, setPageInfo] = useState({ page: null, pages: null })

  useEffect(() => {
    const suivre = () => { setOuverte(alerteDansAdresse()); setCoordination(window.location.hash === '#/coordination') }
    window.addEventListener('hashchange', suivre)
    return () => window.removeEventListener('hashchange', suivre)
  }, [])

  const ouvrir = (id) => { window.location.hash = PREFIXE + encodeURIComponent(id) }
  const fermer = () => { window.location.hash = '' }

  const chargerPage = (ids, info) => { setIdsPage(ids); setPageInfo(info) }

  const position = idsPage.indexOf(ouverte)
  const idPrecedent = position > 0 ? idsPage[position - 1] : null
  const idSuivant = position >= 0 && position < idsPage.length - 1 ? idsPage[position + 1] : null

  const titrePrecedent = idPrecedent ? undefined
    : position === -1 ? "Revenir à la file pour naviguer entre les alertes."
    : pageInfo.page > 1 ? "Première alerte de cette page de la file : revenir à la file pour voir la page précédente."
    : 'Première alerte de la file.'
  const titreSuivant = idSuivant ? undefined
    : position === -1 ? "Revenir à la file pour naviguer entre les alertes."
    : pageInfo.pages && pageInfo.page < pageInfo.pages
      ? "Dernière alerte de cette page de la file : revenir à la file pour voir la page suivante."
      : 'Dernière alerte de la file.'

  return (
    <main>
      <h1>Eidolon <small>file d'alertes, domaines à examiner</small></h1>
      {!coordination && !ouverte && <button onClick={() => { window.location.hash = '#/coordination' }}>Graphe de coordination</button>}
      {coordination ? <Coordination onRetour={fermer} /> : ouverte
        ? (
          <Fiche
            key={ouverte}
            id={ouverte}
            onRetour={fermer}
            idPrecedent={idPrecedent}
            idSuivant={idSuivant}
            titrePrecedent={titrePrecedent}
            titreSuivant={titreSuivant}
            onNaviguer={ouvrir}
          />
        )
        : <File filtres={filtres} setFiltres={setFiltres} onOuvrir={ouvrir} onPageChargee={chargerPage} />}
    </main>
  )
}
