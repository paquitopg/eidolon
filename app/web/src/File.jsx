// E03 : file d'alertes filtrable (indice, source, statut de revue, période, recherche, alertes levées,
// dossiers S8), triable et paginée côté serveur. Les valeurs proposées dans les filtres viennent de l'API
// (facettes) : rien n'est codé en dur. Les compteurs KPI portent sur toutes les alertes, avant filtres.
import { useEffect, useState } from 'react'
import { listerAlertes } from './api.js'
import {
  FAMILLES, Fictif, Motifs, Problemes, Score, StatutRevue, dateCourte, heure, libelleFamilleS8, libelleIndice, libelleSource,
  libelleStatut, neutraliser, neutraliserTexte, nomAffiche, nombre, points, sansPrefixe,
} from './commun.jsx'

export const FILTRES_INITIAUX = {
  indice: '', source: '', statut: '', seulement_levees: false, dossiers_s8: false, recherche: '', depuis: '', jusqu_a: '',
  tri: 'indice_usurpation', ordre: 'desc', page: 1, par_page: 50,
}

// Colonnes de la maquette E01 : domaine, puis le score pour scanner la priorité d'un coup d'œil, le
// second axe S8 (expérimental, distinct du score), ce qui les explique, la provenance et le statut.
const COLONNES = [
  { cle: 'domaine', titre: 'Domaine', w: '21%', triable: true },
  { cle: 'indice_usurpation', titre: 'Score de priorité', w: '12%', triable: true },
  { cle: 'note_s8', titre: 'Second axe S8', w: '10%', triable: true },
  { cle: 'motifs', titre: 'Principaux motifs', w: '18%' },
  { cle: 'references', titre: 'Référence rapprochée', w: '13%' },
  { cle: 'sources', titre: 'Source', w: '8%' },
  { cle: 'observe_le', titre: 'Observé le', w: '9%', triable: true },
  { cle: 'statut_revue', titre: 'Statut de revue', w: '9%' },
]

export function kpiCartes(k) {
  const cartes = [
    { cle: 'analysees', libelle: 'Domaines analysés', detail: 'Alertes courantes, une par domaine', c: 'var(--texte)' },
    { cle: 'levees', libelle: 'Alertes levées', detail: 'Seuil du score franchi (champ « alerte »)', c: 'var(--rouge)' },
    { cle: 'a_examiner', libelle: 'À examiner', detail: 'Au-dessus du seuil, sans revue analyste', c: 'var(--bleu)' },
    { cle: 'a_approfondir', libelle: 'À approfondir', detail: 'Revue en cours, éléments manquants', c: 'var(--ambre)' },
  ]
  // Second axe S8 : seulement si le pipeline l'a produit (EIDOLON_S8=1), comme avant la refonte.
  if (k?.dossiers_s8) {
    cartes.push({ cle: 'dossiers_s8', libelle: 'Dossiers S8', c: 'var(--bleu-moyen)',
      detail: `Second axe, expérimental · dont ${nombre(k.dossiers_s8_sans_alerte)} sans alerte levée` })
  }
  return cartes.map((c) => ({ ...c, v: nombre(k?.[c.cle]) }))
}

// Options d'un filtre : celles des données (facettes), plus la valeur choisie si elle a disparu
// des données entre-temps, pour que le menu montre toujours le filtre réellement appliqué.
// Type d'indice : les cinq familles sont toujours proposées. La facette de l'API ne compte que les indices
// « calculé, positif » : une famille sans positif est affichée comme telle, jamais masquée.
function optionsIndices(facette, choisie) {
  const cles = [...FAMILLES, ...Object.keys(facette).filter((k) => !FAMILLES.includes(k))]
  if (choisie && !cles.includes(choisie)) cles.push(choisie)
  return cles.map((k) => <option key={k} value={k}>{libelleIndice(k)} ({facette[k] ? `${nombre(facette[k])} positif${facette[k] > 1 ? 's' : ''}` : 'aucun positif'})</option>)
}

function options(facette, choisie, libelle) {
  const entrees = Object.entries(facette)
  if (choisie && !(choisie in facette)) entrees.push([choisie, 0])
  return entrees.map(([nom, n]) => <option key={nom} value={nom}>{libelle(nom)} ({nombre(n)})</option>)
}

// Second axe S8 : note et mention « dossier » ; un tiret si le pipeline n'a pas tourné avec EIDOLON_S8=1.
export function SecondAxe({ s8 }) {
  if (!s8) return <span className="discret">—</span>
  const detail = Object.entries(s8.contributions).map(([f, p]) => `${libelleFamilleS8(f)} ${points(p)}`).join(', ')
  return (
    <span title={`${s8.version} (expérimental)${s8.dossier ? ', dossier à approfondir' : ''} : ${detail || 'aucune contribution'}`} style={{ display: 'flex', flexDirection: 'column', gap: 3, alignItems: 'flex-start' }}>
      <span className="mono" style={{ fontWeight: 600 }}>{Math.round(s8.note)}<span className="discret" style={{ fontWeight: 400, fontSize: 11 }}> / 100</span></span>
      {s8.dossier && <span className="motif" style={{ color: 'var(--bleu)', background: 'var(--bleu-clair)', borderColor: 'var(--bleu-bord)', borderStyle: 'solid', fontSize: 11 }}>dossier</span>}
    </span>
  )
}

function Interrupteur({ coche, onChange, libelle, titre }) {
  return (
    <label className="interrupteur" title={titre}>
      <input type="checkbox" role="switch" checked={coche} onChange={(e) => onChange(e.target.checked)} />
      <span className="piste" aria-hidden="true" />
      {libelle}
    </label>
  )
}

export default function File({ filtres, setFiltres, saisie, setSaisie, reinitialiser, onOuvrir, onPageChargee }) {
  const [donnees, setDonnees] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [chargement, setChargement] = useState(true)
  const [essai, setEssai] = useState(0)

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
  }, [filtres, essai])

  // Changer un filtre ramène toujours à la page 1.
  const changer = (nom) => (valeur) => setFiltres((f) => ({ ...f, [nom]: valeur, page: 1 }))
  const trier = (cle) => setFiltres((f) => ({
    ...f, tri: cle, page: 1,
    // Deuxième clic sur la même colonne : on inverse l'ordre. Nouvelle colonne : ordre naturel.
    ordre: f.tri === cle ? (f.ordre === 'desc' ? 'asc' : 'desc') : cle === 'domaine' ? 'asc' : 'desc',
  }))

  const f = filtres
  const facettes = donnees?.facettes ?? { indices: {}, sources: {}, statuts: {} }
  const puces = []
  const puce = (libelle, patch) => puces.push({ libelle, retirer: () => { if ('recherche' in patch) setSaisie(''); setFiltres((x) => ({ ...x, ...patch, page: 1 })) } })
  if (f.recherche) puce(`Domaine contient « ${f.recherche} »`, { recherche: '' })
  if (f.depuis) puce(`Depuis le ${dateCourte(f.depuis)}`, { depuis: '' })
  if (f.jusqu_a) puce(`Jusqu’au ${dateCourte(f.jusqu_a)}`, { jusqu_a: '' })
  if (f.source) puce(`Source : ${libelleSource(f.source)}`, { source: '' })
  if (f.indice) puce(`Indice : ${libelleIndice(f.indice)}`, { indice: '' })
  if (f.statut) puce(`Statut : ${libelleStatut(f.statut)}`, { statut: '' })
  if (f.seulement_levees) puce('Alertes levées uniquement', { seulement_levees: false })
  if (f.dossiers_s8) puce('Dossiers S8 à approfondir', { dossiers_s8: false })
  const filtreActif = puces.length > 0

  const total = donnees?.total ?? 0
  const debut = total ? (donnees.page - 1) * donnees.par_page + 1 : 0
  const fin = donnees ? Math.min(total, donnees.page * donnees.par_page) : 0
  const triLib = COLONNES.find((c) => c.cle === f.tri)?.titre.toLowerCase()

  const clavier = (e, id) => {
    if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOuvrir(id) }
    else if (e.key === 'ArrowDown') { e.preventDefault(); e.currentTarget.nextElementSibling?.focus() }
    else if (e.key === 'ArrowUp') { e.preventDefault(); e.currentTarget.previousElementSibling?.focus() }
  }

  return (
    <section className="page" aria-labelledby="titre-file">
      <div className="page-tete">
        <div>
          <div className="fil">Surveillance <span aria-hidden="true">›</span> File d’alertes</div>
          <h1 id="titre-file" className="titre-page">File d’alertes</h1>
          <p className="sous-titre">Examiner et prioriser les domaines présentant des signaux de risque.</p>
        </div>
        <div style={{ display: 'flex', alignItems: 'baseline', gap: 8, color: 'var(--texte-2)', fontSize: 13 }} aria-live="polite">
          <span className="mono" style={{ fontSize: 20, fontWeight: 600, color: 'var(--texte)' }}>{nombre(total)}</span>
          <span>
            {total > 1 ? 'domaines' : 'domaine'} {filtreActif ? 'correspondant aux filtres' : total > 1 ? 'analysés' : 'analysé'}
            {!filtreActif && donnees?.kpi && <>, dont <strong style={{ color: 'var(--texte)' }}>{nombre(donnees.kpi.a_examiner)}</strong> à examiner</>}
          </span>
          {chargement && donnees && <span style={{ color: 'var(--bleu)' }}>· mise à jour…</span>}
        </div>
      </div>

      <div className="kpi-bande">
        {kpiCartes(donnees?.kpi).map((k) => (
          <div key={k.cle}>
            <span className="trait" style={{ background: k.c }} />
            <div style={{ minWidth: 0 }}>
              <div className="kpi-libelle">{k.libelle}</div>
              <div className="kpi-valeur">{k.v}</div>
            </div>
          </div>
        ))}
      </div>
      <div className="note-page" style={{ marginTop: -10 }}>Indicateurs globaux, calculés sur l’ensemble des alertes avant filtres.</div>

      <div className="filtres" role="search" aria-label="Filtrer la file">
        <div className="filtres-ligne">
          <label className="champ" style={{ flex: '1 1 260px', minWidth: 220 }}>
            <span className="champ-libelle">Domaine</span>
            <span className="saisie-recherche">
              <svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="#5B6472" strokeWidth="1.5" aria-hidden="true"><circle cx="7" cy="7" r="5" /><line x1="10.7" y1="10.7" x2="14.5" y2="14.5" /></svg>
              <input className="saisie" type="search" value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Nom de domaine ou nom d’hôte" />
            </span>
          </label>
          <label className="champ">
            <span className="champ-libelle">Observé depuis</span>
            <input className="saisie" type="date" value={f.depuis} max={f.jusqu_a || undefined} onChange={(e) => changer('depuis')(e.target.value)} />
          </label>
          <label className="champ">
            <span className="champ-libelle">jusqu’au</span>
            <input className="saisie" type="date" value={f.jusqu_a} min={f.depuis || undefined} onChange={(e) => changer('jusqu_a')(e.target.value)} />
          </label>
          <label className="champ" style={{ minWidth: 150 }}>
            <span className="champ-libelle">Source</span>
            <select className="saisie" value={f.source} onChange={(e) => changer('source')(e.target.value)}>
              <option value="">Toutes les sources</option>
              {options(facettes.sources, f.source, libelleSource)}
            </select>
          </label>
          <label className="champ" style={{ minWidth: 170 }}>
            <span className="champ-libelle">Indice calculé, positif</span>
            <select className="saisie" aria-label="Type d’indice" value={f.indice} onChange={(e) => changer('indice')(e.target.value)}>
              <option value="">Tous les indices</option>
              {optionsIndices(facettes.indices, f.indice)}
            </select>
          </label>
          <label className="champ" style={{ minWidth: 150 }}>
            <span className="champ-libelle">Statut de revue</span>
            <select className="saisie" value={f.statut} onChange={(e) => changer('statut')(e.target.value)}>
              <option value="">Tous les statuts</option>
              {options(facettes.statuts, f.statut, libelleStatut)}
            </select>
          </label>
          <Interrupteur coche={f.seulement_levees} onChange={changer('seulement_levees')} libelle="Alertes levées seulement" />
          <Interrupteur coche={f.dossiers_s8} onChange={changer('dossiers_s8')} libelle="Dossiers S8 à approfondir"
            titre="Second axe S8, expérimental : médias potentiellement inventés (B02, B03, B04)" />
        </div>
        <div className="filtres-actifs">
          <span className="etat-cle" style={{ marginRight: 4 }}>Filtres actifs</span>
          {filtreActif ? (
            <>
              {puces.map((p) => (
                <span className="puce" key={p.libelle}>{p.libelle}<button type="button" onClick={p.retirer} aria-label={`Retirer le filtre ${p.libelle}`}>×</button></span>
              ))}
              <button type="button" className="lien-bouton" onClick={reinitialiser} style={{ fontSize: 12.5, marginLeft: 4 }}>Réinitialiser les filtres</button>
            </>
          ) : <span className="discret" style={{ fontSize: 12.5 }}>aucun</span>}
          <span style={{ marginLeft: 'auto', fontSize: 12.5, color: 'var(--texte-2)' }}>Tri : {triLib}, {f.ordre === 'asc' ? 'croissant' : 'décroissant'}</span>
        </div>
      </div>

      {donnees && <Problemes liste={donnees.problemes} />}
      {erreur && donnees && (
        <div role="alert" className="msg msg-erreur">Mise à jour impossible : {neutraliserTexte(erreur)}. Les résultats affichés datent de la requête précédente.</div>
      )}

      <div className="panneau">
        {!donnees && !erreur && (
          <div aria-busy="true" style={{ padding: '8px 0' }}>
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <div key={i} style={{ display: 'grid', gridTemplateColumns: '22% 12% 10% 18% 13% 25%', gap: 16, padding: 'var(--e3) var(--e4)', borderBottom: '1px solid var(--bord-leger)' }}>
                <span className="squelette" /><span className="squelette" style={{ width: '70%' }} /><span className="squelette" style={{ width: '50%' }} /><span className="squelette" /><span className="squelette" style={{ width: '60%' }} /><span className="squelette" style={{ width: '40%' }} />
              </div>
            ))}
            <p style={{ margin: '12px 16px', color: 'var(--texte-3)', fontSize: 13 }}>Chargement de la file…</p>
          </div>
        )}
        {erreur && !donnees && (
          <div role="alert" className="etat-page">
            <span className="surtitre" style={{ color: 'var(--rouge)' }}>Erreur de chargement</span>
            <h2>Impossible de charger les alertes</h2>
            <p>{neutraliserTexte(erreur)}</p>
            <p style={{ color: 'var(--texte-3)', fontSize: 13 }}>Aucune donnée de remplacement n’est affichée : l’absence de résultat ne signifie pas l’absence d’alerte.</p>
            <button type="button" className="bouton" style={{ marginTop: 6 }} onClick={() => setEssai((n) => n + 1)}>Réessayer</button>
          </div>
        )}
        {donnees && total === 0 && (filtreActif ? (
          <div className="etat-page">
            <h2>Aucun résultat pour ces filtres</h2>
            <p>Les filtres masquent les alertes. Ce n’est pas une absence d’alerte.</p>
            <button type="button" className="bouton bouton-secondaire" style={{ marginTop: 6 }} onClick={reinitialiser}>Réinitialiser les filtres</button>
          </div>
        ) : (
          <div className="etat-page">
            <h2>Aucune alerte</h2>
            <p>Aucun domaine à examiner dans les données lues.</p>
            <p style={{ color: 'var(--ambre)', fontSize: 13 }}>Ce résultat ne permet pas de conclure à l’absence de menace : seule la couverture des sources lues a été examinée.</p>
          </div>
        ))}
        {donnees && total > 0 && (
          <>
            <div className="tableau-defile">
              <table className="tableau" style={{ opacity: chargement ? 0.55 : 1 }} aria-busy={chargement}>
                <caption className="sr">File d’alertes : flèches haut et bas pour parcourir, Entrée pour ouvrir la fiche.</caption>
                <thead>
                  <tr>
                    {COLONNES.map((c) => {
                      const actif = f.tri === c.cle
                      return (
                        <th key={c.cle} scope="col" style={{ width: c.w }} aria-sort={actif ? (f.ordre === 'asc' ? 'ascending' : 'descending') : undefined}>
                          {c.triable ? (
                            <button type="button" className="tri" onClick={() => trier(c.cle)}>
                              {c.titre}<span aria-hidden="true" style={{ color: actif ? 'var(--texte)' : 'var(--tirets)' }}>{actif ? (f.ordre === 'asc' ? '↑' : '↓') : '↕'}</span>
                            </button>
                          ) : c.titre}
                        </th>
                      )
                    })}
                    <th scope="col" style={{ width: 36 }}><span className="sr">Ouvrir</span></th>
                  </tr>
                </thead>
                <tbody>
                  {donnees.alertes.map((a) => (
                    <tr key={a.id_alerte} tabIndex={0} className={`cliquable${a.alerte ? ' levee' : ''}`}
                      onClick={() => onOuvrir(a.id_alerte)} onKeyDown={(e) => clavier(e, a.id_alerte)}>
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, minWidth: 0 }}>
                          <span className="domaine" title={neutraliser(nomAffiche(a))}>{neutraliser(nomAffiche(a))}</span>
                          <Fictif oui={a.fictif} notes={a.notes_provenance} />
                        </div>
                        {a.domaine_unicode && <div className="mono discret" style={{ fontSize: 11.5, marginTop: 2 }}>{neutraliser(a.domaine)}</div>}
                      </td>
                      <td><Score valeur={a.indice_usurpation} levee={a.alerte} /></td>
                      <td><SecondAxe s8={a.second_axe} /></td>
                      <td><Motifs motifs={a.motifs} /></td>
                      <td>
                        {a.references.length > 0
                          ? <span className="mono" title={a.references.map((r) => neutraliser(sansPrefixe(r))).join(', ')} style={{ display: 'block', fontSize: 12.5, color: 'var(--bleu)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.references.map((r) => neutraliser(sansPrefixe(r))).join(', ')}</span>
                          : <span className="discret" style={{ fontSize: 12.5 }}>aucune connue</span>}
                      </td>
                      <td style={{ fontSize: 13, color: 'var(--texte-2)' }}>{a.sources.map(libelleSource).join(', ') || '—'}</td>
                      <td>
                        <div className="mono" style={{ fontSize: 12.5 }}>{dateCourte(a.observe_le)}</div>
                        <div className="mono discret" style={{ fontSize: 11.5 }}>{a.observe_le ? heure(a.observe_le) : ''}</div>
                      </td>
                      <td><StatutRevue statut={a.statut_revue} /></td>
                      <td aria-hidden="true" style={{ color: 'var(--texte-3)', textAlign: 'center' }}>›</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <nav className="pagination" aria-label="Pagination">
              <span>{nombre(debut)}–{nombre(fin)} sur {nombre(total)}</span>
              <div style={{ marginLeft: 'auto', display: 'flex', alignItems: 'center', gap: 8 }}>
                <button type="button" className="bouton-cadre" disabled={f.page <= 1} onClick={() => setFiltres((x) => ({ ...x, page: x.page - 1 }))}>← Précédente</button>
                <span className="mono" style={{ fontSize: 12.5, color: 'var(--texte)', padding: '0 4px' }}>Page {donnees.page} sur {donnees.pages}</span>
                <button type="button" className="bouton-cadre" disabled={f.page >= donnees.pages} onClick={() => setFiltres((x) => ({ ...x, page: x.page + 1 }))}>Suivante →</button>
                <select className="saisie" style={{ height: 30, fontSize: 13 }} aria-label="Domaines par page" value={f.par_page}
                  onChange={(e) => setFiltres((x) => ({ ...x, par_page: Number(e.target.value), page: 1 }))}>
                  {[25, 50, 100, 200].map((n) => <option key={n} value={n}>{n} par page</option>)}
                </select>
              </div>
            </nav>
          </>
        )}
      </div>

      <div className="legende">
        <span style={{ fontWeight: 600 }}>Légende des motifs</span>
        <span><span className="motif" style={{ color: 'var(--rouge)', background: 'var(--rouge-fond)', borderColor: 'var(--rouge-bord)', borderStyle: 'solid' }}><span className="glyphe">+</span></span>indice calculé</span>
        <span><span className="motif" style={{ color: 'var(--texte-3)', borderColor: 'var(--tirets)', borderStyle: 'dashed' }}><span className="glyphe">…</span></span>non calculé (ce n’est pas un résultat négatif)</span>
        <span><span className="motif" style={{ color: 'var(--ambre)', background: 'var(--ambre-fond)', borderColor: 'var(--ambre-bord)', borderStyle: 'solid' }}><span className="glyphe">!</span></span>erreur de calcul</span>
        <span><span className="motif" style={{ color: 'var(--bleu)', borderColor: 'var(--bleu-moyen)', borderStyle: 'dotted' }}><span className="glyphe">⏸</span></span>différé par la priorisation P (dans la fiche)</span>
        <span style={{ marginLeft: 'auto' }}>Le score mesure une priorité d’examen, pas une probabilité validée d’ingérence. Domaines neutralisés <span className="mono">[.]</span>, jamais cliquables.</span>
      </div>
    </section>
  )
}
