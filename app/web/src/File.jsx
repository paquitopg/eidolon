// E03 : file d'alertes filtrable (par indice, source, statut de revue), triable et paginée.
// Les valeurs proposées dans les filtres viennent de l'API (facettes) : rien n'est codé en dur.
import { useEffect, useState } from 'react'
import { listerAlertes } from './api.js'
import {
  Fictif, Problemes, dateLisible, libelleIndice, libelleSource, libelleStatut, neutraliser, nomAffiche, sansPrefixe,
} from './commun.jsx'

export const FILTRES_INITIAUX = {
  indice: '', source: '', statut: '', seulement_levees: false, dossiers_s8: false, recherche: '', depuis: '', jusqu_a: '',
  tri: 'indice_usurpation', ordre: 'desc', page: 1, par_page: 50,
}

// Colonnes de la maquette E01 (V0.6) : domaine, puis le score pour scanner la priorité d'un coup
// d'œil, puis ce qui l'explique (motifs, référence), puis la provenance (source, date), le statut.
// « Score de priorité » = indice_usurpation du contrat.
const COLONNES = [
  { cle: 'domaine', titre: 'Domaine', triable: true },
  { cle: 'indice_usurpation', titre: 'Score de priorité', triable: true },
  // Second axe S8 (expérimental) : médias potentiellement inventés. Distinct du score de priorité.
  { cle: 'note_s8', titre: 'Second axe S8', triable: true },
  { cle: 'motifs', titre: 'Principaux motifs' },
  { cle: 'references', titre: 'Référence rapprochée' },
  { cle: 'sources', titre: 'Source' },
  { cle: 'observe_le', titre: 'Observé le', triable: true },
  { cle: 'statut_revue', titre: 'Statut de revue' },
]

// Options d'un filtre : celles des données (facettes), plus la valeur choisie si elle a disparu
// des données entre-temps, pour que le menu montre toujours le filtre réellement appliqué.
function options(facette, choisie, libelle) {
  const entrees = Object.entries(facette)
  if (choisie && !(choisie in facette)) entrees.push([choisie, 0])
  return entrees.map(([nom, n]) => <option key={nom} value={nom}>{libelle(nom)} ({n})</option>)
}

function Motifs({ motifs }) {
  if (!motifs.length) return '—'
  return (
    <span className="motifs">
      {motifs.map((m) => (
        <span
          key={m.indice}
          className={`chip ${m.statut === 'calculé' ? '' : 'chip-nc'}`}
          title={m.statut === 'calculé' ? 'Indice calculé' : "Indice non calculé ou en erreur : ce n'est pas un résultat négatif"}
        >
          {libelleIndice(m.indice)}{m.statut === 'calculé' ? '' : m.statut === 'erreur' ? ' : erreur' : ' : non calculé'}
        </span>
      ))}
    </span>
  )
}

// Cartes KPI de la file (E03, maquette V0.6) : chiffres de pilotage sur toutes les alertes, pas
// seulement celles de la page affichée ou des filtres en cours (comme les facettes).
const CARTES_KPI = [
  { cle: 'analysees', titre: 'Domaines analysés' },
  { cle: 'levees', titre: 'Alertes levées' },
  { cle: 'a_examiner', titre: 'À examiner' },
  { cle: 'a_approfondir', titre: 'À approfondir' },
  { cle: 'dossiers_s8_sans_alerte', titre: 'Dossiers S8 sans alerte', facultatif: true },
]

function CartesKpi({ kpi }) {
  if (!kpi) return null
  return (
    <div className="cartes-kpi">
      {CARTES_KPI.filter((c) => !c.facultatif || kpi[c.cle]).map((c) => (
        <div className="carte" key={c.cle}>
          <p className="carte-titre">{c.titre}</p>
          <p className="carte-valeur">{kpi[c.cle]}</p>
        </div>
      ))}
    </div>
  )
}

function Score({ valeur }) {
  if (valeur === null || valeur === undefined) return <span className="meta">pas encore scoré</span>
  return (
    <span className="score">
      <b>{Math.round(valeur)}</b>
      <span className="barre" aria-hidden="true"><i style={{ width: `${Math.min(100, Math.max(0, valeur))}%` }} /></span>
    </span>
  )
}

// Second axe S8 : note et badge « à approfondir » ; rien si le pipeline n'a pas tourné avec EIDOLON_S8=1.
function SecondAxe({ s8 }) {
  if (!s8) return <span className="meta">—</span>
  const detail = Object.entries(s8.contributions).map(([f, p]) => `${f} ${p} pts`).join(', ')
  return (
    <span title={`${s8.version} (expérimental) : ${detail}`}>
      <b>{Math.round(s8.note)}</b>{s8.dossier && <span className="chip chip-s8"> à approfondir</span>}
    </span>
  )
}

// Attend que la personne ait fini de taper avant d'interroger l'API.
function useDiffere(valeur, delai = 300) {
  const [differee, setDifferee] = useState(valeur)
  useEffect(() => {
    const t = setTimeout(() => setDifferee(valeur), delai)
    return () => clearTimeout(t)
  }, [valeur, delai])
  return differee
}

export default function File({ filtres, setFiltres, onOuvrir, onPageChargee }) {
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [chargement, setChargement] = useState(true)
  const [saisie, setSaisie] = useState(filtres.recherche)
  const recherche = useDiffere(saisie)

  // La recherche tapée ne part qu'une fois la saisie terminée, et ramène à la page 1.
  useEffect(() => {
    if (recherche !== filtres.recherche) setFiltres((f) => ({ ...f, recherche, page: 1 }))
  }, [recherche])

  useEffect(() => {
    const controle = new AbortController()
    setChargement(true)
    listerAlertes(filtres, controle.signal).then(
      (d) => {
        setDonnees(d)
        setErreur(null)
        setChargement(false)
        onPageChargee?.(d.alertes.map((a) => a.id_alerte), { page: d.page, pages: d.pages })
        // Si un filtre a réduit le nombre de pages, on revient à la dernière page qui existe.
        if (filtres.page > d.pages) setFiltres((f) => ({ ...f, page: d.pages }))
      },
      (e) => {
        if (e.name === 'AbortError') return // une requête plus récente a pris le relais
        setErreur(e.message)
        setChargement(false)
      },
    )
    return () => controle.abort()
  }, [filtres])

  // Changer un filtre ramène toujours à la page 1.
  const changer = (nom) => (e) => {
    const valeur = e.target.type === 'checkbox' ? e.target.checked : e.target.value
    setFiltres((f) => ({ ...f, [nom]: valeur, page: 1 }))
  }

  const trier = (cle) =>
    setFiltres((f) => ({
      ...f,
      tri: cle,
      // Deuxième clic sur la même colonne : on inverse l'ordre. Nouvelle colonne : ordre naturel.
      ordre: f.tri === cle ? (f.ordre === 'desc' ? 'asc' : 'desc') : cle === 'domaine' ? 'asc' : 'desc',
      page: 1,
    }))

  const reinitialiser = () => {
    setSaisie('')
    setFiltres(FILTRES_INITIAUX)
  }

  const facettes = donnees?.facettes ?? { indices: {}, sources: {}, statuts: {} }
  const filtreActif = filtres.indice || filtres.source || filtres.statut || filtres.seulement_levees || filtres.dossiers_s8
    || filtres.recherche || filtres.depuis || filtres.jusqu_a

  return (
    <section>
      {donnees?.origine === 'fixtures' && (
        <p className="bandeau">Exemples du contrat (données en partie fictives) : la chaîne T02 n'a pas encore produit de sorties.</p>
      )}
      <CartesKpi kpi={donnees?.kpi} />
      <div className="filtres" role="search">
        <label className="champ">Observé depuis
          <input type="date" value={filtres.depuis} max={filtres.jusqu_a || undefined} onChange={changer('depuis')} />
        </label>
        <label className="champ">jusqu'au
          <input type="date" value={filtres.jusqu_a} min={filtres.depuis || undefined} onChange={changer('jusqu_a')} />
        </label>
        <label className="champ">Source
          <select value={filtres.source} onChange={changer('source')}>
            <option value="">Toutes les sources</option>
            {options(facettes.sources, filtres.source, libelleSource)}
          </select>
        </label>
        <label className="champ">Type d'indice
          <select value={filtres.indice} onChange={changer('indice')}>
            <option value="">Tous les indices</option>
            {options(facettes.indices, filtres.indice, libelleIndice)}
          </select>
        </label>
        <label className="champ">Statut de revue
          <select value={filtres.statut} onChange={changer('statut')}>
            <option value="">Tous les statuts</option>
            {options(facettes.statuts, filtres.statut, libelleStatut)}
          </select>
        </label>
        <label className="champ">Domaine
          <input type="search" placeholder="Rechercher" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
        </label>
        <label className="case">
          <input type="checkbox" checked={filtres.seulement_levees} onChange={changer('seulement_levees')} />
          {' '}Alertes levées seulement
        </label>
        <label className="case" title="Second axe S8, expérimental : médias potentiellement inventés (B02, B03, B04)">
          <input type="checkbox" checked={filtres.dossiers_s8} onChange={changer('dossiers_s8')} />
          {' '}Dossiers S8 à approfondir
        </label>
        {filtreActif && <button onClick={reinitialiser}>Réinitialiser les filtres</button>}
      </div>

      {erreur && <p className="erreur" role="alert">Impossible de charger les alertes : {erreur}</p>}
      {donnees && <Problemes liste={donnees.problemes} />}

      {donnees && (
        <>
          <p className="meta" aria-live="polite">
            {donnees.total} domaine(s) à examiner{filtreActif ? ', selon les filtres' : ''}, triés par{' '}
            {COLONNES.find((c) => c.cle === filtres.tri)?.titre.toLowerCase()}
            {chargement && ' · mise à jour…'}
          </p>
          {donnees.total === 0 ? (
            filtreActif ? (
              <div className="vide">
                <h2>Aucun résultat pour ces filtres</h2>
                <p>Les filtres masquent les alertes. Ce n'est pas une absence d'alerte.</p>
                <button onClick={reinitialiser}>Réinitialiser les filtres</button>
              </div>
            ) : (
              <div className="vide">
                <h2>Aucune alerte</h2>
                <p>Aucun domaine à examiner dans les données lues.</p>
                <p className="bandeau">Ce résultat ne permet pas de conclure à l'absence de menace : seule la couverture des sources lues a été examinée.</p>
              </div>
            )
          ) : (
            <>
              <table className={chargement ? 'attente' : ''}>
                <thead>
                  <tr>
                    {COLONNES.map((c) => (
                      <th
                        key={c.cle}
                        aria-sort={filtres.tri === c.cle ? (filtres.ordre === 'asc' ? 'ascending' : 'descending') : undefined}
                      >
                        {c.triable ? (
                          <button className="lien" onClick={() => trier(c.cle)}>
                            {c.titre}{filtres.tri === c.cle ? (filtres.ordre === 'asc' ? ' ▲' : ' ▼') : ''}
                          </button>
                        ) : c.titre}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {donnees.alertes.map((a) => (
                    <tr
                      key={a.id_alerte}
                      tabIndex={0}
                      onClick={() => onOuvrir(a.id_alerte)}
                      onKeyDown={(e) => e.key === 'Enter' && onOuvrir(a.id_alerte)}
                      className={a.alerte ? 'levee' : ''}
                    >
                      <td className="domaine">{neutraliser(nomAffiche(a))} <Fictif oui={a.fictif} notes={a.notes_provenance} /></td>
                      <td><Score valeur={a.indice_usurpation} /></td>
                      <td><SecondAxe s8={a.second_axe} /></td>
                      <td><Motifs motifs={a.motifs} /></td>
                      <td>{a.references.map((r) => neutraliser(sansPrefixe(r))).join(', ') || <span className="meta">aucune connue</span>}</td>
                      <td>{a.sources.map(libelleSource).join(', ') || '—'}</td>
                      <td className="nowrap">{dateLisible(a.observe_le)}</td>
                      <td><span className={`statut statut-${a.statut_revue.replaceAll(' ', '-')}`}>{libelleStatut(a.statut_revue)}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <nav className="pagination" aria-label="Pages">
                <button disabled={filtres.page <= 1} onClick={() => setFiltres((f) => ({ ...f, page: f.page - 1 }))}>
                  ← Précédente
                </button>
                <span>Page {donnees.page} sur {donnees.pages}</span>
                <button
                  disabled={filtres.page >= donnees.pages}
                  onClick={() => setFiltres((f) => ({ ...f, page: f.page + 1 }))}
                >
                  Suivante →
                </button>
                <select
                  aria-label="Pistes par page"
                  value={filtres.par_page}
                  onChange={(e) => setFiltres((f) => ({ ...f, par_page: Number(e.target.value), page: 1 }))}
                >
                  {[25, 50, 100, 200].map((n) => <option key={n} value={n}>{n} par page</option>)}
                </select>
              </nav>
            </>
          )}
        </>
      )}
      {!donnees && !erreur && <p>Chargement…</p>}
      <p className="note">
        Le score mesure une priorité d'examen, pas une probabilité validée d'ingérence. Un motif en pointillés
        signale un indice non calculé, ce qui n'est pas un résultat négatif.
      </p>
    </section>
  )
}
