// E04 : revue analyste d'un domaine. La décision est envoyée à POST /api/alertes/{id}/revue, qui l'ajoute
// à la suite du fichier de revues (data/out/revues*.jsonl) : la plus récente fait foi, rien n'est effacé.
// Une qualification humaine ne modifie pas le score.
import { useState } from 'react'
import { enregistrerRevue } from './api.js'
import {
  DECISIONS, DEFINITION_DECISION, LIBELLE_BOUTON_DECISION, dateLisible, libelleStatut, neutraliserTexte, styleTon, ton,
} from './commun.jsx'

export default function Revue({ id, alerte, revues, onEnregistree }) {
  const [auteur, setAuteur] = useState(() => { try { return localStorage.getItem('eidolon.auteur') ?? '' } catch { return '' } })
  const [decision, setDecision] = useState('')
  const [note, setNote] = useState('')
  const [manquants, setManquants] = useState('')
  const [erreurs, setErreurs] = useState([])
  const [envoi, setEnvoi] = useState(false)
  const [succes, setSucces] = useState(null)

  const soumettre = (e) => {
    e.preventDefault()
    const err = []
    if (!decision) err.push('Choisir une décision de revue.')
    if (!auteur.trim()) err.push('Renseigner l’identifiant analyste.')
    if (err.length) { setErreurs(err); setSucces(null); return }
    setEnvoi(true); setErreurs([]); setSucces(null)
    try { localStorage.setItem('eidolon.auteur', auteur.trim()) } catch { /* stockage indisponible */ }
    enregistrerRevue(id, { decision, auteur: auteur.trim(), note: note.trim(), elements_manquants: manquants.trim() })
      .then((r) => {
        setNote(''); setManquants(''); setDecision('')
        setSucces(`Revue « ${libelleStatut(r.decision)} » enregistrée par le serveur le ${dateLisible(r.revu_le)}.`)
        onEnregistree?.(auteur.trim())
      }, (x) => setErreurs([neutraliserTexte(x.message)]))
      .finally(() => setEnvoi(false))
  }
  const auteurManque = erreurs.length > 0 && !auteur.trim()

  return (
    <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,1fr) 420px', gap: 16, alignItems: 'start' }}>
      <form className="panneau" onSubmit={soumettre} noValidate>
        <div className="panneau-tete"><h2>Qualifier ce domaine</h2><span style={{ fontSize: 12, color: 'var(--texte-3)' }}><span style={{ color: 'var(--rouge)' }}>*</span> champ obligatoire</span></div>
        <div className="panneau-corps" style={{ gap: 16, padding: '16px 18px' }}>
          <fieldset style={{ border: 0, margin: 0, padding: 0 }}>
            <legend style={{ fontSize: 13, fontWeight: 600, marginBottom: 8 }}>Décision <span style={{ color: 'var(--rouge)' }}>*</span></legend>
            <div role="radiogroup" aria-label="Décision" style={{ display: 'grid', gridTemplateColumns: 'repeat(2,minmax(0,1fr))', gap: 8 }}>
              {DECISIONS.map((d) => {
                const t = ton(d), sel = decision === d
                return (
                  <button key={d} type="button" role="radio" aria-checked={sel} className="carte-decision"
                    style={sel ? { background: t.bg, borderColor: t.fg, boxShadow: `inset 0 0 0 1px ${t.fg}` } : undefined}
                    onClick={() => { setDecision(d); setErreurs([]) }}>
                    <span aria-hidden="true" style={{ fontSize: 15, color: t.fg, lineHeight: 1.2 }}>{t.g}</span>
                    <span>
                      <span style={{ display: 'block', fontSize: 14, fontWeight: 600 }}>{LIBELLE_BOUTON_DECISION[d]}</span>
                      <span style={{ display: 'block', fontSize: 12.5, color: 'var(--texte-2)', marginTop: 2, lineHeight: 1.35 }}>{libelleStatut(d)} : {DEFINITION_DECISION[d]}</span>
                    </span>
                  </button>
                )
              })}
            </div>
          </fieldset>
          <label className="champ">
            <span style={{ fontSize: 13, fontWeight: 600 }}>Identifiant analyste <span style={{ color: 'var(--rouge)' }}>*</span></span>
            <input className="saisie mono" style={{ maxWidth: 320, fontSize: 13, borderColor: auteurManque ? 'var(--rouge)' : undefined }} value={auteur}
              onChange={(e) => setAuteur(e.target.value)} aria-required="true" aria-invalid={auteurManque} placeholder="ex. analyste-01" maxLength={100} />
          </label>
          <label className="champ">
            <span style={{ fontSize: 13, fontWeight: 600 }}>Note de revue <span style={{ fontWeight: 400, color: 'var(--texte-3)' }}>(facultative)</span></span>
            <textarea className="saisie" rows={3} value={note} onChange={(e) => setNote(e.target.value)} maxLength={4000} placeholder="Justification courte, sans mention de vérité terrain" />
          </label>
          <label className="champ">
            <span style={{ fontSize: 13, fontWeight: 600 }}>Éléments manquants <span style={{ fontWeight: 400, color: 'var(--texte-3)' }}>(facultatif)</span></span>
            <textarea className="saisie" rows={2} value={manquants} onChange={(e) => setManquants(e.target.value)} maxLength={4000} placeholder="Ce qu’il manque pour trancher" />
            {decision === 'à approfondir' && <span style={{ fontSize: 12.5, color: 'var(--ambre)' }}>Recommandé avec « À approfondir » : précisez les éléments attendus.</span>}
          </label>
          {erreurs.length > 0 && <div role="alert" className="msg msg-erreur" style={{ fontSize: 13 }}>{erreurs.map((x, i) => <div key={i}>{x}</div>)}</div>}
          {succes && <div role="status" className="msg msg-succes" style={{ fontSize: 13 }}>{succes}</div>}
          <div style={{ display: 'flex', alignItems: 'center', gap: 14, paddingTop: 6, borderTop: '1px solid var(--bord-leger)', flexWrap: 'wrap' }}>
            <button type="submit" className="bouton" disabled={envoi} style={{ height: 38 }}>{envoi ? 'Enregistrement…' : 'Enregistrer la revue'}</button>
            <span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>Une qualification humaine ne modifie pas le score. Un score élevé ne confirme jamais une ingérence.</span>
          </div>
        </div>
      </form>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
        <div className="panneau">
          <div className="panneau-tete"><h2>Historique des revues</h2><span className="mono discret" style={{ fontSize: 12 }}>{revues.length}</span></div>
          <div className="panneau-corps">
            {[...revues].reverse().map((r, i) => {
              const t = ton(r.decision)
              return (
                <div key={i} style={{ display: 'flex', flexDirection: 'column', gap: 3, paddingBottom: 12, borderBottom: '1px solid var(--bord-leger)' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                    <span className="etiquette" style={styleTon(t)}><span aria-hidden="true">{t.g}</span>{libelleStatut(r.decision)}</span>
                    <span className="mono" style={{ fontSize: 12, color: 'var(--texte-2)' }}>{r.auteur}</span>
                    {i === 0 && <span style={{ fontSize: 11, color: 'var(--texte-3)' }}>· fait foi</span>}
                  </div>
                  <span className="mono discret" style={{ fontSize: 11.5 }}>{dateLisible(r.revu_le)}</span>
                  {r.note && <span style={{ fontSize: 13 }}>« {neutraliserTexte(r.note)} »</span>}
                  {r.elements_manquants && <span style={{ fontSize: 12.5, color: 'var(--ambre)' }}>Manque : {neutraliserTexte(r.elements_manquants)}</span>}
                  {r.id_alerte !== alerte.id_alerte && <span style={{ fontSize: 12, color: 'var(--texte-3)' }}>Revue portant sur une version précédente du score.</span>}
                </div>
              )
            })}
            {revues.length === 0 && <span style={{ fontSize: 13, color: 'var(--texte-3)' }}>Aucune revue enregistrée.</span>}
          </div>
        </div>
        <div className="panneau" style={{ padding: '12px 16px', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h2 style={{ fontSize: 14 }}>Définitions</h2>
          {DECISIONS.map((d) => { const t = ton(d); return <div key={d} style={{ fontSize: 12.5, color: 'var(--texte-2)' }}><strong style={{ color: t.fg }}>{t.g} {libelleStatut(d)}</strong> : {DEFINITION_DECISION[d]}</div> })}
          <div style={{ fontSize: 12.5, color: 'var(--texte-2)' }}><strong style={{ color: 'var(--bleu)' }}>○ À examiner</strong> : aucune revue enregistrée, et une alerte S7 levée ou un dossier S8 ouvert (ce n’est pas une décision).</div>
          <div style={{ fontSize: 12.5, color: 'var(--texte-2)' }}><strong style={{ color: 'var(--texte-2)' }}>· Sous le seuil</strong> : aucune revue enregistrée, ni alerte levée ni dossier S8.</div>
          <p style={{ margin: '4px 0 0', fontSize: 12, color: 'var(--texte-3)' }}>Une décision humaine qualifie un domaine. Ni le score ni une alerte levée ne valent « confirmé ».</p>
        </div>
      </div>
    </div>
  )
}
