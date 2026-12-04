// Vue d'ensemble (page d'accueil) : situation de la surveillance sur les données lues. Tous les chiffres
// viennent de GET /api/alertes (kpi et facettes : toutes les alertes, avant filtres) et de /api/sante.
// Aucune tendance ni agrégat n'est reconstruit dans le navigateur.
import { useEffect, useState } from 'react'
import { lirePerimetre, listerAlertes } from './api.js'
import Perimetre from './Perimetre.jsx'
import { origineTexte } from './Coque.jsx'
import { FILTRES_INITIAUX, SecondAxe, kpiCartes } from './File.jsx'
import {
  FAMILLES, Fictif, Motifs, Score, StatutRevue, dateLisible, libelleIndice, libelleSource, libelleStatut, neutraliser, neutraliserTexte,
  nomAffiche, nombre, sansPrefixe, ton,
} from './commun.jsx'

const pct = (n, tot) => (tot ? (n / tot) * 100 : 0)

function Barres({ titre, sous, facette, total, libelle, couleur }) {
  const lignes = Object.entries(facette).sort((a, b) => b[1] - a[1])
  return (
    <div className="panneau" style={{ padding: 'var(--e3) var(--e4)', display: 'flex', flexDirection: 'column', gap: 12 }}>
      <div><h2>{titre}</h2><p className="panneau-sous">{sous}</p></div>
      {lignes.map(([k, n]) => (
        <div key={k} style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) auto', gap: '4px 10px', alignItems: 'center', fontSize: 13 }}>
          <span>{libelle(k)}</span>
          <span className="mono" style={{ textAlign: 'right', whiteSpace: 'nowrap' }}>{nombre(n)} <span className="discret" style={{ fontSize: 11.5 }}>· {Math.round(pct(n, total))} %</span></span>
          <span aria-hidden="true" style={{ gridColumn: '1 / -1', height: 8, background: 'var(--gris)', position: 'relative', borderRadius: 0, overflow: 'hidden' }}>
            <span style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${pct(n, total)}%`, background: couleur }} />
          </span>
        </div>
      ))}
      {lignes.length === 0 && <span className="discret" style={{ fontSize: 13 }}>Aucune valeur dans les données lues.</span>}
    </div>
  )
}

// Couverture des modules sur les données lues : une famille sans aucun indice calculé est signalée comme
// telle (module non exécuté, non construit ou sans signal), jamais présentée comme un résultat négatif.
function CouvertureModules({ indices, total, kpi }) {
  return (
    <div className="panneau">
      <div className="panneau-tete"><h2>Couverture des modules</h2><span className="discret" style={{ fontSize: 12.5 }}>sur les données lues</span></div>
      <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
        {FAMILLES.map((f) => {
          const n = indices[f] ?? 0
          return (
            <li key={f} style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) auto', gap: 'var(--e2)', padding: 'var(--e2) var(--e4)', borderBottom: '1px solid var(--bord-leger)', fontSize: 13 }}>
              <span>{libelleIndice(f)}{n === 0 && <span style={{ display: 'block', fontSize: 12, color: 'var(--ambre-fonce)' }}>Aucun indice positif dans les données lues : module non exécuté, non construit ou sans signal (voir les fiches)</span>}</span>
              <span className="mono" style={{ textAlign: 'right', color: n ? 'var(--texte)' : 'var(--texte-3)' }}>{n ? `${nombre(n)} positif(s)` : '—'}</span>
            </li>
          )
        })}
        <li style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) auto', gap: 'var(--e2)', padding: 'var(--e2) var(--e4)', fontSize: 13 }}>
          <span>Second axe S8 <span className="discret">(expérimental)</span>{!kpi.dossiers_s8 && <span style={{ display: 'block', fontSize: 12, color: 'var(--texte-3)' }}>Aucun dossier : second axe non produit pour ces données, ou aucun dossier atteint</span>}</span>
          <span className="mono" style={{ textAlign: 'right' }}>{kpi.dossiers_s8 ? `${nombre(kpi.dossiers_s8)} dossier(s)` : '—'}</span>
        </li>
      </ul>
      <p className="panneau-pied">« Positif » : indice calculé ayant trouvé un signal (part de {nombre(total)} domaines analysés). La version du score figure dans chaque fiche.</p>
    </div>
  )
}

function TablePrioritaires({ lignes, onOuvrir, avecS8 }) {
  const clavier = (e, id) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); onOuvrir(id) } }
  return (
    <table className="tableau">
      <thead>
        <tr>
          <th scope="col" style={{ width: avecS8 ? '28%' : '32%', paddingLeft: 16 }}>Domaine</th>
          <th scope="col" style={{ width: '14%' }}>Score</th>
          {avecS8 && <th scope="col" style={{ width: '11%' }}>Second axe S8</th>}
          <th scope="col" style={{ width: '20%' }}>Motifs</th>
          <th scope="col" style={{ width: '15%' }}>Référence</th>
          <th scope="col" style={{ width: '14%' }}>Statut</th>
        </tr>
      </thead>
      <tbody>
        {lignes.map((a) => (
          <tr key={a.id_alerte} tabIndex={0} className={`cliquable${a.alerte ? ' levee' : ''}`} onClick={() => onOuvrir(a.id_alerte)} onKeyDown={(e) => clavier(e, a.id_alerte)}>
            <td style={{ paddingLeft: 16 }}><span style={{ display: 'flex', alignItems: 'center', gap: 6, minWidth: 0 }}><span className="domaine" title={neutraliser(nomAffiche(a))}>{neutraliser(nomAffiche(a))}</span><Fictif oui={a.fictif} notes={a.notes_provenance} /></span></td>
            <td><Score valeur={a.indice_usurpation} levee={a.alerte} mention={false} /></td>
            {avecS8 && <td><SecondAxe s8={a.second_axe} /></td>}
            <td><Motifs motifs={a.motifs} /></td>
            <td className="mono" style={{ fontSize: 12.5, color: 'var(--bleu)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{a.references.map((r) => neutraliser(sansPrefixe(r))).join(', ') || <span className="discret" style={{ fontFamily: 'var(--sans)' }}>aucune connue</span>}</td>
            <td><StatutRevue statut={a.statut_revue} /></td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

export default function VueEnsemble({ sante, santeErr, onOuvrir, fileAvec, reessayerSante }) {
  const [levees, setLevees] = useState(null)
  const [prioritaires, setPrioritaires] = useState(null) // seulement s'il n'y a aucune alerte levée
  const [dossiersS8, setDossiersS8] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [essai, setEssai] = useState(0)
  const [manifeste, setManifeste] = useState(null)

  // Manifeste du périmètre : affiché seulement s'il décrit CETTE instance (même fichier de revues que /api/sante).
  useEffect(() => {
    const c = new AbortController()
    lirePerimetre(c.signal).then((m) => setManifeste(m), () => {})
    return () => c.abort()
  }, [])
  const manifesteValide = manifeste && sante?.revues && manifeste.revues === sante.revues ? manifeste : null

  useEffect(() => {
    const c = new AbortController()
    setErreur(null)
    listerAlertes({ ...FILTRES_INITIAUX, seulement_levees: true, par_page: 8 }, c.signal).then((d) => {
      setLevees(d)
      const suites = []
      if (d.total === 0) suites.push(listerAlertes({ ...FILTRES_INITIAUX, par_page: 8 }, c.signal).then(setPrioritaires))
      if (d.kpi?.dossiers_s8) suites.push(listerAlertes({ ...FILTRES_INITIAUX, dossiers_s8: true, tri: 'note_s8', par_page: 5 }, c.signal).then(setDossiersS8))
      return Promise.all(suites)
    }).catch((e) => { if (e.name !== 'AbortError') setErreur(e.message) })
    return () => c.abort()
  }, [essai])

  const d = levees
  const tot = d?.kpi.analysees ?? 0
  const statuts = d ? Object.entries(d.facettes.statuts) : []
  const pbs = sante?.problemes ?? []
  const avecS8 = !!d?.kpi?.dossiers_s8

  return (
    <section className="page">
      <div className="page-tete">
        <div>
          <h1 className="titre-page">Vue d’ensemble</h1>
          <p className="sous-titre">Situation de la surveillance sur les données actuellement lues par Eidolon.</p>
        </div>
        <span className="note-page">Chiffres globaux, sans filtre · aucune surveillance en temps réel n’est revendiquée</span>
      </div>

      <div className="kpis">
        {kpiCartes(d?.kpi).map((k) => (
          <div key={k.cle} className="kpi" style={{ borderTopColor: k.c }}>
            <div className="kpi-libelle">{k.libelle}</div>
            <div className="kpi-valeur">{d ? k.v : '—'}</div>
            <div className="kpi-detail">{k.detail}</div>
          </div>
        ))}
      </div>

      <p className="note-page" style={{ margin: 'calc(-1 * var(--e1)) 0 0' }}>
        « Domaines analysés » : candidats passés par le score, <strong>pas des menaces</strong>. Une alerte levée est une piste à examiner ; seule une revue humaine qualifie un domaine.
      </p>

      {manifesteValide && <Perimetre manifeste={manifesteValide} servisApi={d?.kpi?.analysees} />}

      {erreur && (
        <div role="alert" className="msg msg-erreur" style={{ display: 'flex', gap: 12, alignItems: 'center' }}>
          Impossible de charger la vue d’ensemble : {neutraliserTexte(erreur)}
          <button type="button" className="bouton bouton-petit" style={{ marginLeft: 'auto' }} onClick={() => { setEssai((n) => n + 1); reessayerSante() }}>Réessayer</button>
        </div>
      )}
      {!d && !erreur && <div className="panneau" aria-busy="true" style={{ padding: 24, color: 'var(--texte-3)', fontSize: 13 }}>Chargement des indicateurs…</div>}

      {d && (
        <>
          <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) 400px', gap: 'var(--e4)', alignItems: 'start' }}>
            <div className="colonne">
              <div className="panneau">
                <div className="panneau-tete">
                  <h2>{d.total > 0 ? 'Alertes levées les plus prioritaires' : 'Domaines les plus prioritaires'}</h2>
                  {d.total > 0
                    ? <button type="button" className="lien-bouton sans-souligne" onClick={() => fileAvec({ seulement_levees: true })}>{d.total > 1 ? `Voir les ${nombre(d.total)} alertes levées` : 'Voir l’alerte levée'} ›</button>
                    : <button type="button" className="lien-bouton sans-souligne" onClick={() => fileAvec({})}>Ouvrir la file d’alertes ›</button>}
                </div>
                {d.total > 0 && <TablePrioritaires lignes={d.alertes} onOuvrir={onOuvrir} avecS8={avecS8} />}
                {d.total === 0 && (
                  <>
                    <p className="msg msg-info" style={{ margin: 12, fontSize: 13 }}>Aucune alerte levée dans les données lues : aucun score n’a franchi le seuil. Les domaines ci-dessous restent triés par score de priorité, à examiner.</p>
                    {prioritaires?.alertes.length ? <TablePrioritaires lignes={prioritaires.alertes} onOuvrir={onOuvrir} avecS8={avecS8} />
                      : prioritaires && <p style={{ margin: 0, padding: 16, color: 'var(--texte-3)', fontSize: 13 }}>Aucune alerte dans les données lues.</p>}
                  </>
                )}
              </div>
              {dossiersS8?.alertes.length > 0 && (
                <div className="panneau" style={{ borderTop: '4px solid var(--bleu-moyen)' }}>
                  <div className="panneau-tete">
                    <h2>Dossiers S8 à approfondir <span className="panneau-sous" style={{ display: 'inline' }}>· second axe, expérimental</span></h2>
                    <button type="button" className="lien-bouton sans-souligne" onClick={() => fileAvec({ dossiers_s8: true, tri: 'note_s8' })}>{d.kpi.dossiers_s8 > 1 ? `Voir les ${nombre(d.kpi.dossiers_s8)} dossiers` : 'Voir le dossier'} ›</button>
                  </div>
                  <TablePrioritaires lignes={dossiersS8.alertes} onOuvrir={onOuvrir} avecS8 />
                  <p className="panneau-pied">Médias potentiellement inventés : distinct du score de priorité, ni une probabilité ni un verdict. {nombre(d.kpi.dossiers_s8_sans_alerte)} dossier(s) sans alerte levée.</p>
                </div>
              )}
              <div className="grille-3" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))' }}>
                <div className="panneau" style={{ padding: 'var(--e3) var(--e4)', display: 'flex', flexDirection: 'column', gap: 12 }}>
                  <div><h2>Domaines par statut de revue</h2><p className="panneau-sous">Catégories exclusives : un statut par domaine</p></div>
                  <div aria-hidden="true" style={{ display: 'flex', height: 14, background: 'var(--gris)', gap: 1, borderRadius: 0, overflow: 'hidden' }}>
                    {statuts.filter(([, n]) => n > 0).map(([k, n]) => <span key={k} style={{ width: `${pct(n, tot)}%`, background: ton(k).fg }} />)}
                  </div>
                  <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
                    <tbody>
                      {statuts.map(([k, n]) => (
                        <tr key={k}>
                          <td style={{ padding: '4px 0' }}><span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><span style={{ width: 10, height: 10, borderRadius: 0, background: ton(k).fg }} />{libelleStatut(k)}</span></td>
                          <td className="mono" style={{ padding: '4px 0', textAlign: 'right' }}>{nombre(n)}</td>
                          <td className="mono discret nowrap" style={{ padding: '4px 0 4px 10px', textAlign: 'right', width: 60 }}>{Math.round(pct(n, tot))} %</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <Barres titre="Indices calculés" sous="Part des domaines analysés · un domaine peut cumuler plusieurs indices" facette={d.facettes.indices} total={tot} libelle={libelleIndice} couleur="var(--bleu)" />
                <Barres titre="Observations par source" sous="Part des domaines analysés · un domaine peut être vu par plusieurs sources" facette={d.facettes.sources} total={tot} libelle={libelleSource} couleur="var(--bleu-moyen)" />
              </div>
            </div>

            <div className="colonne">
              <CouvertureModules indices={d.facettes.indices} total={tot} kpi={d.kpi} />
              <div className="panneau">
                <div className="panneau-tete"><h2>Surveillance et qualité des données</h2></div>
                <dl style={{ margin: 0, padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13 }}>
                  <div><dt>Origine</dt><dd>{origineTexte(sante?.origine, santeErr, sante?.provenances)}</dd></div>
                  <div><dt>Intégrité</dt><dd style={{ color: santeErr ? 'var(--rouge)' : pbs.length ? 'var(--ambre)' : 'var(--texte)' }}>{santeErr ? `! Serveur injoignable : ${neutraliserTexte(santeErr)}` : pbs.length ? `! ${pbs.length} problème(s) de données signalé(s)` : sante ? '✓ Aucun problème de données signalé' : '—'}</dd></div>
                  {pbs.length > 0 && <ul style={{ margin: 0, paddingLeft: 18, fontSize: 12.5, color: 'var(--ambre-fonce)' }}>{pbs.map((p, i) => <li key={i}>{neutraliserTexte(p)}</li>)}</ul>}
                  <div><dt>Enregistrements d’alerte lus</dt><dd className="mono">{sante ? nombre(sante.alertes) : '—'}</dd></div>
                  <div><dt>Stockage des revues</dt><dd className="mono" style={{ fontSize: 12, wordBreak: 'break-all' }}>{sante?.revues ?? '—'}</dd></div>
                  <div><dt>Dernière observation lue</dt><dd>{sante?.derniere_observation ? dateLisible(sante.derniere_observation) : '—'}</dd></div>
                </dl>
              </div>
              <button type="button" className="panneau" style={{ textAlign: 'left', padding: '12px 16px', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13.5, color: 'var(--bleu)', fontWeight: 600 }} onClick={() => fileAvec({ statut: 'à approfondir' })}>
                Reprendre les domaines « à approfondir » ({nombre(d.kpi.a_approfondir)})<span aria-hidden="true">›</span>
              </button>
              <a href="#/coordination" className="panneau" style={{ textDecoration: 'none', padding: '12px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 13.5, color: 'var(--bleu)', fontWeight: 600 }}>
                Graphe de coordination éditoriale (E06, fictif)<span aria-hidden="true">›</span>
              </a>
              <div className="panneau-tirets" style={{ padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 4 }}>
                <span className="surtitre">Extension backend requise</span>
                <span style={{ fontSize: 13.5, fontWeight: 600, color: 'var(--texte-2)' }}>Évolution des domaines observés et des alertes</span>
                <span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>Nécessite un agrégat par jour_alerte côté API. Aucune tendance n’est reconstruite dans le navigateur.</span>
              </div>
            </div>
          </div>
        </>
      )}
    </section>
  )
}
