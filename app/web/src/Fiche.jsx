// E04 (première version) : fiche d'un domaine, ses indices, ses observations et sa revue.
// Sera alignée en entier sur la maquette E01 (Chiara, Arthur). Domaines neutralisés en [.], sans lien.
// Montée avec key={id} (App.jsx) : changer d'alerte repart d'un état vide, jamais de l'ancienne fiche.
import { useEffect, useState } from 'react'
import { enregistrerRevue, lireFiche } from './api.js'
import Infrastructure from './Infrastructure.jsx'
import {
  Fictif, LIBELLE_STATUT_INDICE, Problemes, dateLisible, libelleIndice, libelleSource, libelleStatut, neutraliser, neutraliserTexte, nomAffiche,
} from './commun.jsx'

const DECISIONS = ['confirmé', 'à approfondir', 'écarté', 'indéterminé']
// Libellé des boutons (maquette E01 V0.6, à l'impératif) ; la valeur envoyée à l'API reste celle du contrat.
const LIBELLE_BOUTON_DECISION = { confirmé: 'Confirmer', 'à approfondir': 'À approfondir', écarté: 'Écarter', indéterminé: 'Indéterminé' }
// Légende de l'historique (maquette E01 V0.6) : à quoi correspond chaque qualification humaine.
const DEFINITION_DECISION = {
  confirmé: 'ingérence prouvée.',
  'à approfondir': 'action identifiée, il manque des éléments.',
  écarté: 'fausse alerte, explication légitime trouvée.',
  indéterminé: 'éléments insuffisants pour trancher.',
}

// Navigue dans l'ordre d'affichage de la page de file ouverte avant d'entrer sur la fiche.
// Désactivé en bout de page ou si on arrive directement sur la fiche (lien, rechargement) sans
// être passé par la file : le titre (lu aussi par les lecteurs d'écran) dit toujours pourquoi.
function Navigation({ onRetour, idPrecedent, idSuivant, titrePrecedent, titreSuivant, onNaviguer }) {
  return (
    <p className="navigation-fiche">
      <button onClick={onRetour}>← File d'alertes</button>
      <button
        aria-label="Alerte précédente"
        disabled={!idPrecedent}
        title={titrePrecedent}
        onClick={() => onNaviguer(idPrecedent)}
      >
        ← Précédente
      </button>
      <button
        aria-label="Alerte suivante"
        disabled={!idSuivant}
        title={titreSuivant}
        onClick={() => onNaviguer(idSuivant)}
      >
        Suivante →
      </button>
    </p>
  )
}

export default function Fiche({ id, onRetour, idPrecedent, idSuivant, titrePrecedent, titreSuivant, onNaviguer }) {
  const [fiche, setFiche] = useState(null)
  const [erreur, setErreur] = useState(null)
  const [auteur, setAuteur] = useState(() => {
    try { return localStorage.getItem('eidolon.auteur') ?? '' } catch { return '' }
  })
  const [note, setNote] = useState('')
  const [elementsManquants, setElementsManquants] = useState('')
  const [envoi, setEnvoi] = useState(false)
  const [version, setVersion] = useState(0) // incrémenté pour relire la fiche après une revue

  useEffect(() => {
    const controle = new AbortController()
    lireFiche(id, controle.signal).then(
      (f) => { setFiche(f); setErreur(null) },
      (e) => { if (e.name !== 'AbortError') setErreur(e.message) },
    )
    return () => controle.abort()
  }, [id, version])

  const revoir = (decision) => {
    setEnvoi(true)
    try { localStorage.setItem('eidolon.auteur', auteur.trim()) } catch { /* stockage indisponible */ }
    enregistrerRevue(id, { decision, auteur: auteur.trim(), note: note.trim(), elements_manquants: elementsManquants.trim() })
      .then(() => { setNote(''); setElementsManquants(''); setErreur(null); setVersion((v) => v + 1) }, (e) => setErreur(e.message))
      .finally(() => setEnvoi(false))
  }

  if (!fiche) {
    return (
      <section>
        <Navigation
          onRetour={onRetour}
          idPrecedent={idPrecedent}
          idSuivant={idSuivant}
          titrePrecedent={titrePrecedent}
          titreSuivant={titreSuivant}
          onNaviguer={onNaviguer}
        />
        <p className={erreur ? 'erreur' : ''}>{erreur ? neutraliserTexte(erreur) : 'Chargement…'}</p>
      </section>
    )
  }
  const { resume, alerte, candidat, evidence, evidence_manquantes, revues } = fiche
  return (
    <section>
      <Navigation
        onRetour={onRetour}
        idPrecedent={idPrecedent}
        idSuivant={idSuivant}
        titrePrecedent={titrePrecedent}
        titreSuivant={titreSuivant}
        onNaviguer={onNaviguer}
      />
      <h2 className="domaine">{neutraliser(nomAffiche(resume))} <Fictif oui={resume.fictif} notes={resume.notes_provenance} /></h2>
      {resume.notes_provenance.length > 0 && (
        <p className="bandeau">Données en partie fictives : {resume.notes_provenance.join(' ')}</p>
      )}
      <Problemes liste={fiche.problemes} />
      <p className="bandeau">Le score priorise les alertes, il ne constitue pas un verdict.</p>
      <p>{alerte.explication ? neutraliserTexte(alerte.explication) : 'Pas encore passé par le score.'}</p>
      <div className="cartes-score">
        <div className="carte">
          <p className="carte-titre">Score de priorité <span className="carte-origine">· automatique</span></p>
          {alerte.indice_usurpation == null ? (
            <p className="carte-valeur meta">Pas encore scoré</p>
          ) : (
            <>
              <p className="carte-valeur">{Math.round(alerte.indice_usurpation)} <span className="carte-unite">/ 100</span></p>
              <p className="meta">observé le {dateLisible(resume.observe_le)}</p>
            </>
          )}
        </div>
        <div className="carte">
          <p className="carte-titre">Statut de revue <span className="carte-origine">· humain</span></p>
          <p className="carte-valeur">{libelleStatut(resume.statut_revue)}</p>
          <p className="meta">
            {revues.length === 0 ? 'Aucune revue enregistrée' : `dernière revue le ${dateLisible(revues[revues.length - 1].revu_le)}`}
          </p>
        </div>
      </div>
      {fiche.second_axe && (
        <>
          <h3>Second axe S8 <small>({fiche.second_axe.version}, expérimental)</small></h3>
          <p className="bandeau">
            Médias potentiellement inventés : distinct du score de priorité, ce n'est ni une probabilité ni un verdict.
          </p>
          <div className="cartes-score">
            <div className="carte">
              <p className="carte-titre">Note S8 <span className="carte-origine">· automatique</span></p>
              <p className="carte-valeur">{Math.round(fiche.second_axe.note)} <span className="carte-unite">/ 100</span></p>
              <p className="meta">
                {fiche.second_axe.dossier ? 'dossier à approfondir' : 'sous le seuil'} (seuil {fiche.second_axe.seuil},
                {' '}{fiche.second_axe.familles} famille(s) d'indices)
              </p>
            </div>
            <div className="carte">
              <p className="carte-titre">Contributions</p>
              <p>{Object.entries(fiche.second_axe.contributions).map(([f, p]) => `${f} : ${p} pts`).join(' · ') || '—'}</p>
              <p className="meta">
                Analysés : {fiche.second_axe.evaluees.join(', ') || 'aucun'}
                {fiche.second_axe.inconnues.length > 0 && ` · non calculés : ${fiche.second_axe.inconnues.join(', ')} (au plus ${Math.round(fiche.second_axe.borne_haute)})`}
                {fiche.second_axe.hors_chaine.length > 0 && ` · pas encore dans la chaîne : ${fiche.second_axe.hors_chaine.join(', ')}`}
              </p>
            </div>
          </div>
        </>
      )}
      {fiche.autres_alertes.length > 0 && (
        <p className="meta">Autres alertes pour ce domaine (autres versions du score) : {neutraliserTexte(fiche.autres_alertes.join(', '))}</p>
      )}

      <h3>Indices</h3>
      {evidence.length === 0 ? <p className="vide">Aucun indice pour ce domaine.</p> : (
        <table>
          <thead><tr><th>Indice</th><th>Nom d'hôte</th><th>Statut</th><th>Force</th><th>Poids</th><th>Référence</th><th>Explication</th><th>Calculé le</th></tr></thead>
          <tbody>
            {evidence.map((e) => (
              <tr key={e.id_evidence}>
                <td>{libelleIndice(e.indice)} <small>{e.version_indice}</small> <Fictif oui={e.provenance.nature === 'fictif'} notes={[e.provenance.note]} /></td>
                <td className="domaine">{neutraliser(e.nom_hote)}</td>
                <td><span className={`badge indice-${e.statut}`}>{LIBELLE_STATUT_INDICE[e.statut] ?? e.statut}</span>{e.raison ? ` (${e.raison})` : ''}</td>
                <td>{e.force ?? '—'}</td>
                <td>{alerte.contributions[e.indice] ?? 'n/a'}</td>
                <td className="domaine">{e.cible ? neutraliser(e.cible) : '—'}</td>
                <td>{e.explication ? neutraliserTexte(e.explication) : '—'}</td>
                <td className="nowrap">{dateLisible(e.calcule_le)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {evidence_manquantes.length > 0 && (
        <p className="erreur">{evidence_manquantes.length} indice(s) cité(s) par l'alerte mais introuvable(s).</p>
      )}

      <Infrastructure candidat={candidat} evidence={evidence} domainesLies={fiche.domaines_lies ?? []} onNaviguer={onNaviguer} />

      <h3>Observations</h3>
      {candidat ? (
        <ul>
          {candidat.observations.map((o, i) => (
            <li key={i}>{libelleSource(o.source)} · {dateLisible(o.observe_le)} · <span className="domaine">{neutraliser(o.nom_hote)}</span> <small>({o.ref_brute})</small></li>
          ))}
        </ul>
      ) : <p className="erreur">Candidat introuvable dans les données.</p>}

      <h3>Revue analyste</h3>
      <p className="meta">Identifiant requis · note et éléments manquants facultatifs.</p>
      <div className="revue">
        <input aria-label="Identifiant analyste" placeholder="identifiant analyste" value={auteur} onChange={(e) => setAuteur(e.target.value)} />
        <input aria-label="Note de revue" placeholder="note de revue (facultative)" value={note} onChange={(e) => setNote(e.target.value)} />
        <input
          aria-label="Éléments manquants"
          placeholder="éléments manquants (si nécessaire)"
          value={elementsManquants}
          onChange={(e) => setElementsManquants(e.target.value)}
        />
        {DECISIONS.map((d) => (
          <button key={d} disabled={!auteur.trim() || envoi} onClick={() => revoir(d)}>{LIBELLE_BOUTON_DECISION[d]}</button>
        ))}
      </div>
      <p className="meta">Une qualification humaine ne modifie pas le score.</p>
      {erreur && <p className="erreur" role="alert">{neutraliserTexte(erreur)}</p>}
      <h3>Historique des revues</h3>
      <div className="historique-revues">
        {revues.length === 0 ? <p className="meta">Aucune revue enregistrée.</p> : (
          <ul>
            {revues.map((r, i) => (
              <li key={i}>
                {dateLisible(r.revu_le)} · {r.auteur} : {libelleStatut(r.decision)}{r.note ? `, « ${r.note} »` : ''}
                {r.elements_manquants && <span className="meta"> — manque : {r.elements_manquants}</span>}
                {r.id_alerte !== alerte.id_alerte && <span className="meta"> (sur une version précédente du score)</span>}
              </li>
            ))}
          </ul>
        )}
        <ul className="legende-decisions meta">
          {DECISIONS.map((d) => (
            <li key={d}>{libelleStatut(d)} : {DEFINITION_DECISION[d]}</li>
          ))}
        </ul>
      </div>
    </section>
  )
}
