// E04 : fiche d'investigation d'un domaine : synthèse, indices, infrastructure (E05), contenu et visuel
// (B04, B05), observations, revue analyste. Domaines neutralisés en [.], jamais cliquables.
// L'interface ne recalcule rien : score, contributions, seuil et explications viennent du backend.
// Montée avec key={id} (App.jsx) : changer d'alerte repart d'un état vide, jamais de l'ancienne fiche.
import { useEffect, useState } from 'react'
import { lireFiche } from './api.js'
import Infrastructure from './Infrastructure.jsx'
import ContenuVisuel from './ContenuVisuel.jsx'
import Revue from './Revue.jsx'
import {
  Etiquette, FAMILLES, Fictif, libelleRaison, statutAffiche, LIBELLE_REFERENTIEL, LIBELLE_STATUT_INDICE, Problemes, StatutRevue,
  changements, dateLisible, decimal, diff, libelleFamilleS8, libelleIndice, libelleSource, libelleStatut, neutraliser,
  neutraliserTexte, nomAffiche, points, prefixe, sansPrefixe, styleTon, ton,
} from './commun.jsx'

const ONGLETS = [['synthese', 'Synthèse'], ['indices', 'Indices'], ['infra', 'Infrastructure'], ['contenu', 'Contenu et visuel'], ['observations', 'Observations'], ['revue', 'Revue analyste']]
const ORDRE_STATUT = ['calculé', 'absent', 'erreur', 'différé', 'non_calculé']

function Navigation({ nav, onNaviguer }) {
  return (
    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap' }}>
      <nav aria-label="Fil d’Ariane" style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 13, color: 'var(--texte-3)' }}>
        <a href="#/file" style={{ fontWeight: 600 }}>← File d’alertes</a><span aria-hidden="true">/</span><span>Fiche d’investigation</span>
      </nav>
      <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
        <span style={{ fontSize: 12.5, color: 'var(--texte-3)', marginRight: 4 }}>{nav.position}</span>
        <button type="button" className="bouton-cadre" aria-label="Alerte précédente" disabled={!nav.idPrecedent} title={nav.titrePrecedent} onClick={() => onNaviguer(nav.idPrecedent)}>← Précédente</button>
        <button type="button" className="bouton-cadre" aria-label="Alerte suivante" disabled={!nav.idSuivant} title={nav.titreSuivant} onClick={() => onNaviguer(nav.idSuivant)}>Suivante →</button>
      </div>
    </div>
  )
}

const provenanceTexte = (p) => (p ? `${p.nature}${p.nature === 'fictif' && p.note ? ` (${p.note})` : ''}` : '—')

export default function Fiche({ id, nav, onNaviguer, onRevue }) {
  const [fiche, setFiche] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [version, setVersion] = useState(0) // incrémenté pour relire la fiche après une revue
  const [onglet, setOnglet] = useState('synthese')
  const [copie, setCopie] = useState(false)

  useEffect(() => {
    const controle = new AbortController()
    lireFiche(id, controle.signal).then(
      (f) => { setFiche(f); setErreur(null) },
      (e) => { if (e.name !== 'AbortError') setErreur(e.message) },
    )
    return () => controle.abort()
  }, [id, version])

  const copier = (texte) => {
    const fin = () => { setCopie(true); setTimeout(() => setCopie(false), 1600) }
    try { navigator.clipboard.writeText(texte).then(fin, fin) } catch { fin() }
  }

  if (!fiche) {
    const titre = neutraliser(id.replace(/^alert:/, '').replace(/:[^:]*$/, ''))
    return (
      <section className="page">
        <Navigation nav={nav} onNaviguer={onNaviguer} />
        {erreur ? (
          <div role="alert" className="panneau" style={{ borderColor: 'var(--rouge-bord)', padding: 24, display: 'flex', flexDirection: 'column', gap: 8, alignItems: 'flex-start' }}>
            <span className="surtitre" style={{ color: 'var(--rouge)' }}>Fiche indisponible</span>
            <p style={{ margin: 0 }}>{neutraliserTexte(erreur)}</p>
            <div style={{ display: 'flex', gap: 8, marginTop: 6 }}>
              <button type="button" className="bouton" onClick={() => { setErreur(null); setVersion((v) => v + 1) }}>Réessayer</button>
              <a href="#/file" className="bouton bouton-secondaire" style={{ textDecoration: 'none' }}>Revenir à la file</a>
            </div>
          </div>
        ) : (
          <div aria-busy="true" className="panneau" style={{ padding: 24, display: 'flex', flexDirection: 'column', gap: 14 }}>
            <span style={{ fontSize: 12, color: 'var(--texte-3)' }}>Chargement de la fiche…</span>
            <span className="mono" style={{ fontSize: 24, color: 'var(--tirets)' }}>{titre}</span>
            <span className="squelette" style={{ width: '60%' }} /><span className="squelette" style={{ width: '40%' }} />
          </div>
        )}
      </section>
    )
  }

  const { resume, alerte, candidat, evidence, evidence_manquantes, revues } = fiche
  const sc = alerte.indice_usurpation
  const comptes = { indices: evidence.length, observations: candidat?.observations.length ?? 0, revue: revues.length }
  return (
    <section className="page">
      <Navigation nav={nav} onNaviguer={onNaviguer} />

      <div className="fiche-tete">
        <div style={{ padding: 'var(--e5) var(--e6)', minWidth: 0 }}>
          <div className="surtitre">Fiche d’investigation · domaine observé</div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginTop: 6, flexWrap: 'wrap' }}>
            <h1 className="mono" style={{ margin: 0, fontSize: 26, fontWeight: 600, letterSpacing: '-.01em', wordBreak: 'break-all' }}>{neutraliser(nomAffiche(resume))}</h1>
            <Fictif oui={resume.fictif} notes={resume.notes_provenance} />
            <button type="button" className="bouton-cadre" style={{ height: 28, display: 'inline-flex', alignItems: 'center', gap: 6, fontSize: 12.5 }} onClick={() => copier(neutraliser(resume.domaine))}>
              <svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.4" aria-hidden="true"><rect x="5" y="5" width="9" height="9" /><path d="M11 5V2H2v9h3" /></svg>
              {copie ? 'Copié (neutralisé)' : 'Copier'}
            </button>
          </div>
          {resume.domaine_unicode && <div className="mono discret" style={{ fontSize: 12.5, marginTop: 4 }}>forme encodée : {neutraliser(resume.domaine)}</div>}
          <dl>
            <div><dt>Première observation</dt><dd className="mono" style={{ fontSize: 13 }}>{dateLisible(resume.observe_le)}</dd></div>
            <div><dt>Sources de collecte</dt><dd style={{ fontSize: 13.5 }}>{resume.sources.map(libelleSource).join(', ') || '—'}</dd></div>
            <div><dt>Références rapprochées</dt><dd style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
              {resume.references.length ? resume.references.map((x) => (
                <span key={x} className="mono" style={{ fontSize: 13, color: 'var(--bleu)' }}>{neutraliser(sansPrefixe(x))} <span style={{ fontFamily: 'var(--sans)', fontSize: 12, color: 'var(--texte-3)' }}>· {LIBELLE_REFERENTIEL[prefixe(x)] ?? 'Référentiel'}</span></span>
              )) : <span style={{ fontSize: 13, color: 'var(--texte-3)' }}>aucune référence désignée</span>}
            </dd></div>
            <div><dt>Décision du score</dt><dd style={{ fontSize: 13.5 }}>
              {sc == null ? <span className="discret">Pas encore passé par le score</span> : alerte.alerte ? <span style={{ color: 'var(--rouge)', fontWeight: 600 }}>▲ Alerte levée</span> : <span style={{ color: 'var(--texte-2)' }}>Alerte non levée</span>}
            </dd></div>
            <div><dt>Statut de revue</dt><dd style={{ marginTop: 3 }}><StatutRevue statut={resume.statut_revue} /></dd></div>
            <div><dt>Provenance des données</dt><dd style={{ fontSize: 13 }}>
              {resume.fictif ? <span style={{ color: 'var(--ambre)', fontWeight: 600 }}>Contient des enregistrements fictifs</span> : <span>Réelle (tous les enregistrements affichés)</span>}
              <div className="discret" style={{ fontSize: 12 }}>alerte : {alerte.provenance?.nature ?? '—'} · candidat : {candidat?.provenance?.nature ?? 'introuvable'} · indices fictifs : {evidence.filter((e) => e.provenance.nature === 'fictif').length}/{evidence.length}</div>
            </dd></div>
          </dl>
        </div>
        <div className="fiche-score">
          <div className="surtitre">Score de priorité · automatique</div>
          {sc != null ? (
            <>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: 6 }}>
                <span className="mono" style={{ fontSize: 44, fontWeight: 600, lineHeight: 1 }}>{Math.round(sc)}</span>
                <span className="mono discret" style={{ fontSize: 15 }}>/ 100</span>
              </div>
              <div aria-hidden="true" style={{ height: 8, background: 'var(--gris)', position: 'relative', borderRadius: 0, overflow: 'hidden' }}>
                <span style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${Math.max(0, Math.min(100, sc))}%`, background: alerte.alerte ? 'var(--rouge)' : 'var(--bleu-moyen)' }} />
              </div>
              {sc !== Math.round(sc) && <div className="mono discret" style={{ fontSize: 11.5 }}>valeur exacte : {decimal(sc, 1)}</div>}
            </>
          ) : <div style={{ fontSize: 18, color: 'var(--texte-3)', border: '1px dashed var(--tirets)', padding: '8px 10px', background: 'var(--blanc)', borderRadius: 'var(--rayon)' }}>Pas encore scoré</div>}
          <div className="mono discret" style={{ fontSize: 11.5 }}>version du score : {alerte.versions?.score ?? 'non renseignée'}</div>
          {fiche.second_axe && (
            <div style={{ fontSize: 12.5, color: 'var(--texte-2)', borderTop: '1px solid var(--bord)', paddingTop: 8 }}>
              Second axe S8 : <b className="mono">{Math.round(fiche.second_axe.note)}</b> / 100 {fiche.second_axe.dossier && <span style={{ color: 'var(--bleu)', fontWeight: 600 }}>· dossier à approfondir</span>}
            </div>
          )}
          <p style={{ margin: 'auto 0 0', fontSize: 12.5, color: 'var(--texte-2)', lineHeight: 1.4, paddingTop: 8, borderTop: '1px solid var(--bord)' }}>Le score priorise les alertes, il ne constitue pas un verdict.</p>
        </div>
      </div>

      {resume.notes_provenance.length > 0 && (
        <div className="msg msg-avert" style={{ display: 'flex', gap: 10 }}>
          <span style={{ fontWeight: 700, whiteSpace: 'nowrap' }}>Données en partie fictives</span><span>{resume.notes_provenance.join(' ')}</span>
        </div>
      )}
      <Problemes liste={fiche.problemes} />
      {erreur && <div role="alert" className="msg msg-erreur">Relecture de la fiche impossible : {neutraliserTexte(erreur)}. Les informations affichées peuvent être périmées.</div>}

      <div role="tablist" aria-label="Sections de la fiche" className="onglets">
        {ONGLETS.map(([k, libelle]) => (
          <button key={k} type="button" role="tab" id={`onglet-${k}`} aria-selected={onglet === k} aria-controls={`panneau-${k}`} className="onglet" onClick={() => setOnglet(k)}>
            {libelle}{comptes[k] != null && <span className="compte">{comptes[k]}</span>}
          </button>
        ))}
      </div>
      <div role="tabpanel" id={`panneau-${onglet}`} aria-labelledby={`onglet-${onglet}`}>
        {onglet === 'synthese' && <Synthese fiche={fiche} allerA={setOnglet} onNaviguer={onNaviguer} />}
        {onglet === 'indices' && <Indices evidence={evidence} alerte={alerte} manquantes={evidence_manquantes} />}
        {onglet === 'infra' && <Infrastructure candidat={candidat} evidence={evidence} domainesLies={fiche.domaines_lies ?? []} domaine={neutraliser(nomAffiche(resume))} onNaviguer={onNaviguer} />}
        {onglet === 'contenu' && <ContenuVisuel evidence={evidence} />}
        {onglet === 'observations' && <Observations candidat={candidat} evidence={evidence} revues={revues} />}
        {onglet === 'revue' && <Revue id={id} alerte={alerte} revues={revues} onEnregistree={(auteur) => { onRevue?.(auteur); setVersion((v) => v + 1) }} />}
      </div>
    </section>
  )
}

// ------------------------------------------------------------------ Synthèse

function Caracteres({ liste }) {
  return (
    <div className="mono" style={{ fontSize: 'clamp(15px,1.5vw,22px)', display: 'flex', flexWrap: 'wrap', lineHeight: 1.5 }}>
      {liste.map((x, i) => (
        <span key={i} className={`carac${x.t === 'ajout' ? ' carac-ajout' : x.t === 'retrait' ? ' carac-retrait' : x.c === '.' ? ' carac-point' : ''}`}>{x.c === '.' ? '[.]' : x.c}</span>
      ))}
    </div>
  )
}

function Synthese({ fiche, allerA, onNaviguer }) {
  const { resume, alerte, evidence, revues } = fiche
  const contributions = alerte.contributions ?? {}
  // Comparaison lexicale : seulement les indices de nom (une ressemblance visuelle ou de contenu n'est pas un écart de caractères).
  const vus = new Set()
  const comparaisons = evidence
    .filter((e) => e.indice === 'nom' && e.statut === 'calculé' && e.cible)
    .filter((e) => { const k = `${e.nom_hote}|${e.cible}`; if (vus.has(k)) return false; vus.add(k); return true })
    .map((e) => { const ref = sansPrefixe(e.cible); return { e, ref, d: diff(e.nom_hote, ref), ch: changements(e.nom_hote, ref) } })
  const positifs = Object.entries(contributions).filter(([, v]) => v > 0).map(([k]) => k)
  const inclus = new Set(Object.keys(contributions))
  const exclus = evidence.filter((e) => !inclus.has(e.indice))
  const couverture = FAMILLES.map((fam) => {
    const es = evidence.filter((e) => e.indice === fam)
    const statut = ORDRE_STATUT.find((o) => es.some((e) => statutAffiche(e) === o)) ?? 'manquant'
    const e = es.find((x) => statutAffiche(x) === statut)
    return {
      fam, statut,
      libelleStatut: statut === 'manquant' ? 'Aucun enregistrement' : LIBELLE_STATUT_INDICE[statut],
      raison: e?.raison ? libelleRaison(e) : statut === 'manquant' ? 'module absent de l’alerte' : e?.force && e.force !== 'aucune' ? `force ${e.force}` : '',
      contribution: contributions[fam] != null ? points(contributions[fam]) : '',
    }
  })
  const nCalc = couverture.filter((x) => x.statut === 'calculé' || x.statut === 'absent').length
  const derniere = revues[revues.length - 1]
  const lies = fiche.domaines_lies ?? []
  const s8 = fiche.second_axe

  return (
    <div className="deux-colonnes">
      <div className="principale">
        <div className="panneau">
          <div className="panneau-tete">
            <h2>Comparaison des domaines</h2>
            <div style={{ display: 'flex', gap: 14, fontSize: 12, color: 'var(--texte-2)', flexWrap: 'wrap' }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}><span style={{ width: 12, height: 12, background: 'var(--rouge-surligne)', borderBottom: '2px solid var(--rouge)' }} />présent seulement dans le domaine observé</span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5 }}><span style={{ width: 12, height: 12, background: 'var(--bleu-clair)', borderBottom: '2px solid var(--bleu)' }} />présent seulement dans la référence</span>
            </div>
          </div>
          {comparaisons.map(({ e, ref, d, ch }) => (
            <div key={e.id_evidence} style={{ padding: 16, borderBottom: '1px solid var(--bord-leger)', display: 'flex', flexDirection: 'column', gap: 14 }}>
              <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,max-content) minmax(0,1fr)', gap: '10px 16px', alignItems: 'center' }}>
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--rouge)', letterSpacing: '.04em', textTransform: 'uppercase' }}>Domaine observé</span>
                <Caracteres liste={d.obs} />
                <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--bleu)', letterSpacing: '.04em', textTransform: 'uppercase' }}>Référence rapprochée</span>
                <Caracteres liste={d.ref} />
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6, alignItems: 'center' }}>
                {ch.map((x, i) => (
                  <span key={i} style={{ display: 'inline-flex', gap: 6, alignItems: 'center', height: 24, padding: '0 9px', background: 'var(--fond)', border: '1px solid var(--bord)', borderRadius: 0, fontSize: 12.5 }}>
                    <span style={{ fontWeight: 600, color: 'var(--bleu)' }}>{x.type}</span><span className="mono" style={{ color: 'var(--texte-2)' }}>{neutraliserTexte(x.detail)}</span>
                  </span>
                ))}
                <span style={{ marginLeft: 'auto', fontSize: 12, color: 'var(--texte-3)' }}>{LIBELLE_REFERENTIEL[prefixe(e.cible)] ?? 'Référentiel'} · <span className="mono">{e.version_indice}</span> · force {e.force}</span>
              </div>
              <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}><span className="discret">Explication de l’indice : </span>{neutraliserTexte(e.explication)}</p>
              <span className="sr">Référence : {neutraliser(ref)}</span>
            </div>
          ))}
          {comparaisons.length === 0 && <p style={{ margin: 0, padding: 16, color: 'var(--texte-3)', fontSize: 13.5 }}>Aucun indice de nom calculé ne désigne de référence imitée pour ce domaine. La comparaison lexicale n’est donc pas applicable.</p>}
          <p className="panneau-pied">Une ressemblance de nom ne prouve pas une usurpation. Le surlignage est une aide de lecture calculée à l’affichage ; il n’intervient pas dans le score.</p>
        </div>

        <div className="panneau">
          <div className="panneau-tete"><h2>Comprendre le score</h2><span className="mono discret" style={{ fontSize: 11.5 }}>{alerte.versions?.score ?? ''}</span></div>
          <div className="panneau-corps" style={{ gap: 16 }}>
            {positifs.length === 1 && (
              <div className="msg msg-info"><strong>Signal unique.</strong> {positifs[0] === 'nom' ? 'Le score repose uniquement sur la ressemblance du nom. Aucun autre indice n’y contribue.' : `Le score repose sur un seul indice : ${libelleIndice(positifs[0])}.`}</div>
            )}
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-3)', marginBottom: 4 }}>Explication produite par le backend</div>
              <p style={{ margin: 0, fontSize: 15, lineHeight: 1.45, borderLeft: '2px solid var(--bord)', paddingLeft: 12 }}>{alerte.explication ? neutraliserTexte(alerte.explication) : 'Pas encore passé par le score : aucune explication disponible.'}</p>
            </div>
            <div>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-3)', marginBottom: 8 }}>Indices inclus dans le calcul · contribution déclarée</div>
              {Object.entries(contributions).map(([k, v]) => (
                <div key={k} style={{ display: 'grid', gridTemplateColumns: '180px minmax(0,1fr) 72px', gap: 12, alignItems: 'center', padding: '5px 0' }}>
                  <span style={{ fontSize: 13.5 }}>{libelleIndice(k)}</span>
                  <span aria-hidden="true" style={{ height: 10, background: 'var(--gris)', position: 'relative', borderRadius: 0, overflow: 'hidden' }}><span style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${Math.max(0, Math.min(100, v))}%`, background: 'var(--bleu)' }} /></span>
                  <span className="mono" style={{ fontSize: 13, textAlign: 'right' }}>{points(v)}</span>
                </div>
              ))}
              {Object.keys(contributions).length === 0
                ? <p style={{ margin: 0, fontSize: 13, color: 'var(--texte-3)' }}>Aucune contribution déclarée par le score.</p>
                : <p style={{ margin: '6px 0 0', fontSize: 12, color: 'var(--texte-3)' }}>Points sur 100, tels que déclarés par le score ({alerte.versions?.score ?? 'version non renseignée'}) ; leur somme donne l’indice. La barre représente ces points sur l’échelle de 0 à 100.</p>}
            </div>
            {exclus.length > 0 && (
              <div>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-3)', marginBottom: 8 }}>Indices présents mais non retenus dans les contributions</div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                  {exclus.map((e) => (
                    <Etiquette key={e.id_evidence} statut={statutAffiche(e)} className="motif"
                      libelle={`${libelleIndice(e.indice)} · ${LIBELLE_STATUT_INDICE[statutAffiche(e)] ?? e.statut}${e.raison ? ` (${libelleRaison(e)})` : ''}`} />
                  ))}
                </div>
              </div>
            )}
            <div style={{ display: 'flex', gap: 24, flexWrap: 'wrap', paddingTop: 12, borderTop: '1px solid var(--bord-leger)', fontSize: 13, color: 'var(--texte-2)' }}>
              <span><span className="discret">Décision d’alerte : </span>{alerte.alerte ? <strong style={{ color: 'var(--rouge)' }}>seuil franchi</strong> : <strong>seuil non franchi</strong>} (champ <span className="mono">alerte</span> du backend)</span>
              <span><span className="discret">Identifiant : </span><span className="mono" style={{ fontSize: 12 }}>{neutraliserTexte(alerte.id_alerte)}</span></span>
            </div>
            <p style={{ margin: 0, fontSize: 12.5, color: 'var(--texte-3)' }}>L’interface ne recalcule rien : contributions, seuil et explication proviennent de l’enregistrement d’alerte. Une revue humaine ne modifie pas le score.</p>
          </div>
        </div>

        {s8 && <BlocS8 s8={s8} />}
      </div>

      <div className="laterale">
        <div className="panneau">
          <div className="panneau-tete"><h2>Couverture des indices</h2></div>
          <div className="panneau-corps">
            <span style={{ fontSize: 14, fontWeight: 600 }}>{nCalc} famille{nCalc > 1 ? 's' : ''} calculée{nCalc > 1 ? 's' : ''} sur {FAMILLES.length}</span>
            <div aria-hidden="true" style={{ display: 'grid', gridTemplateColumns: 'repeat(5,1fr)', gap: 3 }}>
              {couverture.map((c) => { const ok = c.statut === 'calculé' || c.statut === 'absent'; return <span key={c.fam} style={{ height: 8, borderRadius: 0, background: ok ? 'var(--bleu)' : 'var(--blanc)', border: `1px ${ok ? 'solid' : 'dashed'} ${ok ? 'var(--bleu)' : 'var(--tirets)'}` }} /> })}
            </div>
            <ul style={{ listStyle: 'none', margin: 0, padding: 0 }}>
              {couverture.map((c) => {
                const t = ton(c.statut)
                return (
                  <li key={c.fam} style={{ display: 'grid', gridTemplateColumns: '22px minmax(0,1fr) auto', gap: 8, alignItems: 'start', padding: '8px 0', borderTop: '1px solid var(--bord-leger)' }}>
                    <span aria-hidden="true" className="glyphe" style={{ width: 20, height: 20, display: 'flex', alignItems: 'center', justifyContent: 'center', fontSize: 12, borderWidth: 1, borderRadius: 0, ...styleTon(t) }}>{t.g}</span>
                    <span style={{ minWidth: 0 }}><span style={{ display: 'block', fontSize: 13.5 }}>{libelleIndice(c.fam)}</span><span style={{ display: 'block', fontSize: 12, color: t.fg }}>{c.libelleStatut} <span className="discret">{c.raison}</span></span></span>
                    <span className="mono" style={{ fontSize: 12, color: 'var(--texte-2)' }}>{c.contribution}</span>
                  </li>
                )
              })}
            </ul>
            <p style={{ margin: 0, fontSize: 12, color: 'var(--texte-3)', lineHeight: 1.4 }}>La couverture décrit les preuves disponibles. Elle ne mesure ni la fiabilité ni la probabilité. Une preuve manquante n’est jamais une preuve négative.</p>
            <button type="button" className="lien-bouton" onClick={() => allerA('indices')}>Voir le détail des indices</button>
          </div>
        </div>

        <div className="panneau">
          <div className="panneau-tete"><h2>Revue analyste</h2></div>
          <div className="panneau-corps" style={{ gap: 10 }}>
            <span><StatutRevue statut={resume.statut_revue} /></span>
            <span style={{ fontSize: 13, color: 'var(--texte-2)' }}>{derniere ? `${libelleStatut(derniere.decision)} · ${derniere.auteur} · ${dateLisible(derniere.revu_le)}` : 'Aucune revue enregistrée'}</span>
            <button type="button" className="bouton" style={{ justifyContent: 'center' }} onClick={() => allerA('revue')}>Qualifier ce domaine</button>
          </div>
        </div>

        <div className="panneau">
          <div className="panneau-tete"><h2>Domaines liés</h2><span className="mono discret" style={{ fontSize: 12 }}>{lies.length}</span></div>
          <div className="panneau-corps" style={{ gap: 6 }}>
            {lies.map((l) => (
              <div key={l.id_candidat} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8 }}>
                <span className="mono" style={{ fontSize: 13 }}>{neutraliser(l.domaine)}</span>
                {l.id_alerte ? <button type="button" className="lien-bouton sans-souligne" onClick={() => onNaviguer(l.id_alerte)}>Ouvrir la fiche ›</button> : <span className="discret" style={{ fontSize: 12 }}>pas d’alerte</span>}
              </div>
            ))}
            {lies.length === 0 && <span style={{ fontSize: 13, color: 'var(--texte-3)' }}>Aucun domaine lié par l’indice d’infrastructure.</span>}
            <button type="button" className="lien-bouton" style={{ marginTop: 4 }} onClick={() => allerA('infra')}>Analyse d’infrastructure</button>
          </div>
        </div>
        {fiche.autres_alertes.length > 0 && (
          <div style={{ fontSize: 12.5, color: 'var(--texte-3)', padding: '0 4px' }}>Autres alertes pour ce domaine (autres versions du score) : <span className="mono">{neutraliserTexte(fiche.autres_alertes.join(', '))}</span></div>
        )}
      </div>
    </div>
  )
}

// Second axe S8 (expérimental) : médias potentiellement inventés. Distinct du score de priorité.
function BlocS8({ s8 }) {
  return (
    <div className="panneau" style={{ borderTop: '4px solid var(--bleu-moyen)' }}>
      <div className="panneau-tete">
        <h2>Second axe S8 <span className="panneau-sous" style={{ display: 'inline' }}>· médias potentiellement inventés · expérimental</span></h2>
        <span className="mono discret" style={{ fontSize: 11.5 }}>{s8.version}</span>
      </div>
      <div className="panneau-corps" style={{ gap: 14 }}>
        <div className="msg msg-info" style={{ fontSize: 13 }}>Distinct du score de priorité : ce n’est ni une probabilité ni un verdict. Le second axe n’écrase rien du score B06.</div>
        <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,220px) minmax(0,1fr)', gap: 20, alignItems: 'start' }}>
          <div>
            <div className="surtitre">Note S8 · automatique</div>
            <div style={{ display: 'flex', alignItems: 'baseline', gap: 6, marginTop: 4 }}>
              <span className="mono" style={{ fontSize: 34, fontWeight: 600, lineHeight: 1.1 }}>{Math.round(s8.note)}</span><span className="mono discret">/ 100</span>
            </div>
            <div style={{ fontSize: 13, marginTop: 6, fontWeight: 600, color: s8.dossier ? 'var(--bleu)' : 'var(--texte-2)' }}>{s8.dossier ? 'Dossier à approfondir' : 'Sous le seuil de dossier'}</div>
            <div className="discret" style={{ fontSize: 12 }}>seuil {decimal(s8.seuil, 2)} · {s8.familles} famille(s) d’indices &gt; 0 (2 requises)</div>
          </div>
          <div>
            <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--texte-3)', marginBottom: 8 }}>Contributions (points de Shapley sur 100, somme = note)</div>
            {Object.entries(s8.contributions).map(([f, v]) => (
              <div key={f} style={{ display: 'grid', gridTemplateColumns: '170px minmax(0,1fr) 72px', gap: 12, alignItems: 'center', padding: '4px 0' }}>
                <span style={{ fontSize: 13.5 }}>{libelleFamilleS8(f)}</span>
                <span aria-hidden="true" style={{ height: 10, background: 'var(--gris)', position: 'relative', borderRadius: 0, overflow: 'hidden' }}><span style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: `${Math.max(0, Math.min(100, v))}%`, background: 'var(--bleu-moyen)' }} /></span>
                <span className="mono" style={{ fontSize: 13, textAlign: 'right' }}>{points(v)}</span>
              </div>
            ))}
            {Object.keys(s8.contributions).length === 0 && <p style={{ margin: 0, fontSize: 13, color: 'var(--texte-3)' }}>Aucune famille ne contribue.</p>}
            <dl style={{ margin: '10px 0 0', display: 'grid', gridTemplateColumns: 'repeat(3,minmax(0,1fr))', gap: 10, fontSize: 12.5 }}>
              <div><dt>Familles analysées</dt><dd>{(s8.evaluees ?? []).map(libelleFamilleS8).join(', ') || 'aucune'}</dd></div>
              <div><dt>Non calculées</dt><dd>{(s8.inconnues ?? []).length ? `${s8.inconnues.map(libelleFamilleS8).join(', ')} (note au plus ${decimal(s8.borne_haute, 1)})` : 'aucune'}</dd></div>
              <div><dt>Pas encore dans la chaîne</dt><dd>{(s8.hors_chaine ?? []).map(libelleFamilleS8).join(', ') || 'aucune'}</dd></div>
            </dl>
          </div>
        </div>
      </div>
    </div>
  )
}

// ------------------------------------------------------------------ Indices

function Indices({ evidence, alerte, manquantes }) {
  const [ouverts, setOuverts] = useState({})
  const familles = new Set(evidence.map((e) => e.indice))
  const absentes = FAMILLES.filter((x) => !familles.has(x))
  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
      {manquantes.length > 0 && <div role="alert" className="msg msg-erreur">{manquantes.length} indice(s) cité(s) par l’alerte mais introuvable(s) dans les données.</div>}
      {evidence.length === 0 && <div className="vide-tirets">Aucun indice pour ce domaine.</div>}
      {evidence.map((e) => {
        const t = ton(statutAffiche(e))
        const ouvert = !!ouverts[e.id_evidence]
        const contribution = alerte.contributions?.[e.indice]
        return (
          <article key={e.id_evidence} className="panneau" style={{ borderLeft: `3px ${t.bs} ${t.fg}` }}>
            <header style={{ display: 'flex', alignItems: 'center', gap: 12, padding: '12px 16px', borderBottom: '1px solid var(--bord-leger)', flexWrap: 'wrap' }}>
              <h3 style={{ margin: 0, fontSize: 15, fontWeight: 600 }}>{libelleIndice(e.indice)}</h3>
              <span className="mono discret" style={{ fontSize: 12 }}>{e.version_indice}</span>
              <Fictif oui={e.provenance.nature === 'fictif'} notes={[e.provenance.note]} />
              <span style={{ marginLeft: 'auto' }}><Etiquette statut={statutAffiche(e)} libelle={LIBELLE_STATUT_INDICE[statutAffiche(e)] ?? e.statut} className="motif" /></span>
            </header>
            <div className="panneau-corps">
              <p style={{ margin: 0, fontSize: 14.5, lineHeight: 1.45 }}>{e.explication ? neutraliserTexte(e.explication) : 'Aucune explication fournie.'}</p>
              {e.raison && <p style={{ margin: 0, fontSize: 13, color: 'var(--texte-2)' }}>Raison de non-calcul : <strong>{libelleRaison(e)}</strong>. Ce n’est pas un résultat négatif.</p>}
              {e.statut === 'erreur' && <p style={{ margin: 0, fontSize: 13, color: 'var(--ambre)' }}>L’indice a échoué : le score a continué sans lui. Ce n’est pas un résultat négatif.</p>}
              <dl style={{ margin: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(140px,1fr))', gap: '10px 18px' }}>
                <div><dt>Nom d’hôte</dt><dd className="mono" style={{ fontSize: 12.5, wordBreak: 'break-all' }}>{neutraliser(e.nom_hote)}</dd></div>
                <div><dt>Référence</dt><dd className="mono" style={{ fontSize: 12.5, color: 'var(--bleu)', wordBreak: 'break-all' }}>{e.cible ? neutraliser(sansPrefixe(e.cible)) : '—'}</dd></div>
                <div><dt>Force</dt><dd style={{ fontSize: 13 }}>{e.force ?? 'non applicable'}</dd></div>
                <div><dt>Valeur (0–1)</dt><dd className="mono" style={{ fontSize: 12.5 }}>{e.valeur == null ? '—' : decimal(e.valeur)}</dd></div>
                <div><dt>Contribution au score</dt><dd style={{ fontSize: 13 }}>{contribution != null ? points(contribution) : 'non utilisée par le score'}</dd></div>
                <div><dt>Calculé le</dt><dd className="mono" style={{ fontSize: 12 }}>{dateLisible(e.calcule_le)}</dd></div>
              </dl>
              <div style={{ fontSize: 12.5, color: 'var(--texte-2)' }}><span className="discret">Provenance : </span>{provenanceTexte(e.provenance)}</div>
              <button type="button" className="lien-bouton sans-souligne" aria-expanded={ouvert} onClick={() => setOuverts((o) => ({ ...o, [e.id_evidence]: !o[e.id_evidence] }))}>
                {ouvert ? 'Masquer les détails techniques' : 'Détails techniques'}
              </button>
              {ouvert && (
                <div style={{ background: 'var(--fond)', border: '1px solid var(--bord)', borderRadius: 'var(--rayon)', padding: 'var(--e2) var(--e3)', display: 'flex', flexDirection: 'column', gap: 6 }}>
                  <div style={{ fontSize: 12, color: 'var(--texte-3)' }}>Identifiant : <span className="mono" style={{ color: 'var(--texte)' }}>{neutraliserTexte(e.id_evidence)}</span></div>
                  <div style={{ fontSize: 12, color: 'var(--texte-3)' }}>Candidats liés : <span className="mono" style={{ color: 'var(--texte)' }}>{(e.candidats_lies ?? []).map((x) => neutraliser(x.replace(/^cand:/, ''))).join(', ') || '—'}</span></div>
                  <pre className="pre">{neutraliserTexte(JSON.stringify(e.details ?? {}, null, 2))}</pre>
                </div>
              )}
            </div>
          </article>
        )
      })}
      {absentes.length > 0 && (
        <div className="vide-tirets">Aucun enregistrement pour : <strong>{absentes.map(libelleIndice).join(', ')}</strong>. Ces familles n’ont pas tourné sur ce domaine ; leur absence n’est pas un résultat négatif.</div>
      )}
    </div>
  )
}

// ------------------------------------------------------------------ Observations

function Observations({ candidat, evidence, revues }) {
  const evts = []
  const certs = new Map()
  for (const o of candidat?.observations ?? []) {
    evts.push({ t: o.observe_le, type: 'Observation par la source', src: libelleSource(o.source), hote: neutraliser(o.nom_hote), ref: o.ref_brute, prec: o.precision_date === 'jour' ? 'précision : jour' : 'précision : seconde', c: 'var(--bleu)' })
    if (o.certificat?.serie) {
      const k = `${o.certificat.emetteur}|${o.certificat.serie}`
      const l = certs.get(k) ?? { ...o.certificat, noms: new Set() }
      l.noms.add(o.nom_hote)
      certs.set(k, l)
    }
  }
  for (const c of certs.values()) if (c.valide_des) evts.push({ t: c.valide_des, type: 'Début de validité du certificat', src: c.emetteur ?? '—', hote: [...c.noms].map(neutraliser).join(', '), ref: `série ${c.serie}`, prec: 'déclaré par le certificat', c: 'var(--texte-3)' })
  const calc = {}
  for (const e of evidence) (calc[e.calcule_le] ??= []).push(libelleIndice(e.indice))
  for (const [t, l] of Object.entries(calc)) evts.push({ t, type: 'Calcul des indices', src: 'Pipeline Eidolon', hote: '', ref: [...new Set(l)].join(' · '), prec: 'analyse automatique', c: 'var(--ambre)' })
  for (const r of revues) evts.push({ t: r.revu_le, type: `Revue analyste : ${libelleStatut(r.decision)}`, src: r.auteur, hote: '', ref: r.note ? `« ${neutraliserTexte(r.note)} »` : '', prec: 'décision humaine', c: 'var(--texte)' })
  evts.sort((a, b) => (a.t ?? '').localeCompare(b.t ?? ''))
  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) 320px', gap: 16, alignItems: 'start' }}>
      <div className="panneau">
        <div className="panneau-tete"><h2>Chronologie</h2></div>
        {!candidat && <div className="msg msg-erreur" style={{ margin: 16 }}>Candidat introuvable dans les données : observations indisponibles.</div>}
        <ol className="chrono" style={{ listStyle: 'none', margin: 0, padding: 'var(--e4)' }}>
          {evts.map((ev, i) => (
            <li key={i}>
              <span className="mono" style={{ fontSize: 12, color: 'var(--texte-2)', paddingTop: 1, textAlign: 'right' }}>{dateLisible(ev.t)}</span>
              <span aria-hidden="true" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', alignSelf: 'stretch' }}><span style={{ width: 10, height: 10, borderRadius: 0, background: ev.c, marginTop: 3, flexShrink: 0 }} /><span style={{ flex: 1, width: 1, background: 'var(--bord)', minHeight: 28 }} /></span>
              <div style={{ paddingBottom: 16, minWidth: 0 }}>
                <div style={{ fontSize: 14, fontWeight: 600 }}>{ev.type}</div>
                <div style={{ fontSize: 12.5, color: 'var(--texte-2)' }}>{ev.src} · {ev.prec}</div>
                {ev.hote && <div className="mono" style={{ fontSize: 12.5, marginTop: 2 }}>{ev.hote}</div>}
                {ev.ref && <div className="mono discret" style={{ fontSize: 11.5, marginTop: 2, wordBreak: 'break-all' }}>{ev.ref}</div>}
              </div>
            </li>
          ))}
        </ol>
      </div>
      <div className="panneau" style={{ padding: 'var(--e3) var(--e4)', display: 'flex', flexDirection: 'column', gap: 10, fontSize: 13, color: 'var(--texte-2)' }}>
        <h2 style={{ fontSize: 14 }}>Lire les dates</h2>
        <p style={{ margin: 0 }}><strong>Date d’enregistrement du domaine</strong> : non collectée (pas de RDAP).</p>
        <p style={{ margin: 0 }}><strong>Certificate Transparency</strong> : heure de réception du certificat. Ce n’est pas la date d’enregistrement du domaine.</p>
        <p style={{ margin: 0 }}><strong>Afnic quotidien</strong> : date de publication du fichier, qui liste les domaines créés la veille (précision au jour).</p>
        <p style={{ margin: 0 }}><strong>Calcul des indices</strong> et <strong>revue analyste</strong> : horodatages du pipeline et des décisions humaines.</p>
      </div>
    </div>
  )
}
