// Interface analyste : vue d'ensemble, file d'alertes (E03), fiche domaine (E04, E05), investigations et
// coordination (E06), sources, méthodologie. Vocabulaire : « indice », « piste ». Jamais « faux média » ni « verdict ».
// Routage par l'adresse (hash) : bouton Retour du navigateur et liens partageables.
//   #/                  vue d'ensemble (accueil)        #/file            file d'alertes
//   #/alerte/<id>       fiche d'un domaine               #/coordination    graphe de coordination E06
//   #/investigations    investigations (dont E06)        #/sources, #/methodologie
//   #/propagation       propagation Bluesky entre comptes (E06, D04 → D02)
import { useCallback, useEffect, useState } from 'react'
import { lireSante } from './api.js'
import Coque from './Coque.jsx'
import File, { FILTRES_INITIAUX } from './File.jsx'
import Fiche from './Fiche.jsx'
import VueEnsemble from './VueEnsemble.jsx'
import Investigations from './Investigations.jsx'
import Propagation from './Propagation.jsx'
import Sources from './Sources.jsx'
import Methodologie from './Methodologie.jsx'

const PREFIXE = '#/alerte/'
const PAGES = ['file', 'investigations', 'coordination', 'propagation', 'sources', 'methodologie']

function lireRoute() {
  const h = window.location.hash
  if (h.startsWith(PREFIXE)) {
    try {
      const id = decodeURIComponent(h.slice(PREFIXE.length))
      if (id) return { page: 'fiche', id }
    } catch { /* adresse mal formée : on revient à la file */ }
    return { page: 'file', id: null }
  }
  const p = h.replace(/^#\/?/, '')
  return { page: PAGES.includes(p) ? p : 'vue', id: null }
}

function auteurMemorise() {
  try { return localStorage.getItem('eidolon.auteur') ?? '' } catch { return '' }
}

export default function App() {
  const [route, setRoute] = useState(lireRoute)
  // Les filtres vivent ici pour être retrouvés intacts en revenant de la fiche.
  const [filtres, setFiltres] = useState(FILTRES_INITIAUX)
  const [saisie, setSaisie] = useState('')
  const [sante, setSante] = useState(null)
  const [santeErr, setSanteErr] = useState(null)
  const [analyste, setAnalyste] = useState(auteurMemorise)
  // Ids de la page de file actuellement chargée, dans leur ordre d'affichage, et la pagination
  // qui va avec : sert au précédent/suivant de la fiche, sans refaire d'appel à l'API. Reste vide si
  // on arrive directement sur une fiche par son adresse : précédent/suivant sont alors désactivés.
  const [idsPage, setIdsPage] = useState([])
  const [pageInfo, setPageInfo] = useState({ page: null, pages: null })

  useEffect(() => {
    const suivre = () => {
      setRoute((avant) => {
        const r = lireRoute()
        if (r.page !== avant.page || r.id !== avant.id) window.scrollTo(0, 0)
        return r
      })
    }
    window.addEventListener('hashchange', suivre)
    return () => window.removeEventListener('hashchange', suivre)
  }, [])

  const chargerSante = useCallback(() => {
    const c = new AbortController()
    lireSante(c.signal).then((s) => { setSante(s); setSanteErr(null) }, (e) => { if (e.name !== 'AbortError') setSanteErr(e.message) })
    return () => c.abort()
  }, [])
  useEffect(chargerSante, [chargerSante])

  // La recherche tapée (en-tête ou file) ne part qu'une fois la saisie terminée, et ramène à la page 1.
  useEffect(() => {
    const t = setTimeout(() => setFiltres((f) => (saisie === f.recherche ? f : { ...f, recherche: saisie, page: 1 })), 300)
    return () => clearTimeout(t)
  }, [saisie])

  const aller = (h) => { window.location.hash = h }
  const ouvrir = (id) => aller(PREFIXE + encodeURIComponent(id))
  // Ouvre la file avec un jeu de filtres précis (raccourcis de la vue d'ensemble).
  const fileAvec = (patch) => { setSaisie(''); setFiltres({ ...FILTRES_INITIAUX, ...patch }); aller('#/file') }
  const chercher = () => { setFiltres((f) => ({ ...f, recherche: saisie, page: 1 })); if (route.page !== 'file') aller('#/file') }
  const reinitialiser = () => { setSaisie(''); setFiltres(FILTRES_INITIAUX) }

  const position = idsPage.indexOf(route.id)
  const idPrecedent = position > 0 ? idsPage[position - 1] : null
  const idSuivant = position >= 0 && position < idsPage.length - 1 ? idsPage[position + 1] : null
  const navFiche = {
    idPrecedent, idSuivant,
    position: position >= 0 ? `${position + 1} / ${idsPage.length} sur cette page de la file` : 'Hors du contexte de la file',
    titrePrecedent: idPrecedent ? 'Alerte précédente de la file'
      : position === -1 ? 'Ouvrir la fiche depuis la file pour naviguer entre les alertes.'
      : pageInfo.page > 1 ? 'Première alerte de cette page de la file : revenir à la file pour voir la page précédente.'
      : 'Première alerte de la file.',
    titreSuivant: idSuivant ? 'Alerte suivante de la file'
      : position === -1 ? 'Ouvrir la fiche depuis la file pour naviguer entre les alertes.'
      : pageInfo.pages && pageInfo.page < pageInfo.pages ? 'Dernière alerte de cette page de la file : revenir à la file pour voir la page suivante.'
      : 'Dernière alerte de la file.',
  }

  let contenu
  if (route.page === 'fiche') {
    contenu = (
      <Fiche key={route.id} id={route.id} nav={navFiche} onNaviguer={ouvrir}
        onRevue={(auteur) => setAnalyste(auteur)} />
    )
  } else if (route.page === 'file') {
    contenu = (
      <File filtres={filtres} setFiltres={setFiltres} saisie={saisie} setSaisie={setSaisie} reinitialiser={reinitialiser}
        onOuvrir={ouvrir} onPageChargee={(ids, info) => { setIdsPage(ids); setPageInfo(info) }} />
    )
  } else if (route.page === 'investigations' || route.page === 'coordination') {
    contenu = <Investigations focusCoordination={route.page === 'coordination'} origine={sante?.origine} />
  } else if (route.page === 'propagation') {
    contenu = <Propagation onRetour={() => aller('#/investigations')} />
  } else if (route.page === 'sources') {
    contenu = <Sources />
  } else if (route.page === 'methodologie') {
    contenu = <Methodologie />
  } else {
    contenu = <VueEnsemble sante={sante} santeErr={santeErr} onOuvrir={ouvrir} fileAvec={fileAvec} reessayerSante={chargerSante} />
  }

  return (
    <Coque page={route.page} sante={sante} santeErr={santeErr} analyste={analyste}
      saisie={saisie} onSaisie={setSaisie} onChercher={chercher}>
      {contenu}
    </Coque>
  )
}
