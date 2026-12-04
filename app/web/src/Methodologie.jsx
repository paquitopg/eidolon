// Méthodologie : comment une observation devient une piste d'examen, et ce que la plateforme peut ou ne
// peut pas conclure. Page documentaire : les versions réellement utilisées figurent dans chaque fiche.
import { DECISIONS, DEFINITION_DECISION, LIBELLE_STATUT_INDICE, libelleStatut, ton } from './commun.jsx'

const ETAPES = [
  ['Collecte', 'Flux CT et listes Afnic. Chaque enregistrement brut garde sa référence (fichier, ligne).'],
  ['Normalisation', 'Un Candidate par domaine enregistrable, toutes sources fusionnées. Les domaines officiels des médias sont écartés ici.'],
  ['Détection des indices', 'Chaque indice produit une Evidence versionnée, avec statut, force et explication.'],
  ['Fusion et scoring', 'Le score versionné combine les Evidence en un indice d’usurpation de 0 à 100, avec la contribution de chaque indice en points.'],
  ['Priorisation', 'Le franchissement du seuil lève une alerte. La file est triée par priorité d’examen.'],
  ['Revue humaine', 'L’analyste qualifie le domaine. La décision est conservée à part et ne modifie pas le score.'],
]

const FAMILLES = [
  ['Ressemblance du nom (B01)', 'Proximité lexicale entre un nom d’hôte observé et une référence : nom entier, changement d’extension, lettre ajoutée ou substituée.'],
  ['Commune et presse (B02)', 'Nom combinant un lieu et un mot de presse. Piste de détection, pas une preuve : de vrais médias locaux ont ce type de nom.'],
  ['Infrastructure (B03)', 'Faits de groupe : certificat partagé, même nom sur plusieurs extensions, rafales d’enregistrement. Les certificats mutualisés d’hébergeur sont ignorés.'],
  ['Contenu (B04, D3lta)', 'Titres du site comparés aux articles récents des médias de référence : copier-coller ou reformulation.'],
  ['Ressemblance visuelle (B05)', 'Logo d’un média ou d’une institution reconnu dans la page par un modèle siamois, à partir d’une capture. Captures désactivées par défaut (cadre F02) : l’indice est alors « non calculé ».'],
]

export default function Methodologie() {
  return (
    <section className="page">
      <div className="page-tete">
        <div>
          <div className="fil">Documentation <span aria-hidden="true">›</span> Méthodologie</div>
          <h1 className="titre-page">Méthodologie</h1>
          <p className="sous-titre">Comment une observation devient une piste d’examen, et ce que la plateforme peut ou ne peut pas conclure.</p>
        </div>
      </div>
      <ol aria-label="Chaîne de traitement" className="panneau" style={{ listStyle: 'none', margin: 0, padding: 0, display: 'grid', gridTemplateColumns: 'repeat(auto-fit,minmax(170px,1fr))' }}>
        {ETAPES.map(([titre, texte], i) => (
          <li key={titre} style={{ padding: 16, borderRight: i < ETAPES.length - 1 ? '1px solid var(--bord-leger)' : 0, background: i === ETAPES.length - 1 ? 'var(--fond)' : undefined }}>
            <div className="mono discret" style={{ fontSize: 12 }}>{String(i + 1).padStart(2, '0')}</div>
            <div style={{ fontSize: 15, fontWeight: 600, marginTop: 4 }}>{titre}</div>
            <p style={{ margin: '6px 0 0', fontSize: 12.5, color: 'var(--texte-2)' }}>{texte}</p>
          </li>
        ))}
      </ol>
      <div style={{ display: 'grid', gridTemplateColumns: 'minmax(0,3fr) minmax(0,2fr)', gap: 12, alignItems: 'start' }}>
        <div className="colonne">
          <div className="panneau">
            <div className="panneau-tete"><h2>Familles d’indices</h2></div>
            <table className="tableau-simple" style={{ fontSize: 13.5 }}>
              <tbody>
                {FAMILLES.map(([nom, texte]) => (
                  <tr key={nom}><th scope="row" style={{ paddingLeft: 18, width: 220, background: 'transparent', fontSize: 13.5, color: 'var(--texte)' }}>{nom}</th><td>{texte}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
          <div className="panneau">
            <div className="panneau-tete"><h2>Scores et axes</h2><span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>La version utilisée est affichée dans chaque fiche</span></div>
            <div className="panneau-corps" style={{ fontSize: 13.5, color: 'var(--texte-2)' }}>
              <p style={{ margin: 0 }}><strong style={{ color: 'var(--texte)' }}>Score de priorité (indice d’usurpation).</strong> Deux méthodes versionnées existent : règles pondérées (score-v0, par défaut) et corroboration (score-c1, S7), choisie par configuration. Chaque contribution est donnée en points sur 100 ; leur somme est l’indice.</p>
              <p style={{ margin: 0 }}><strong style={{ color: 'var(--texte)' }}>Second axe S8 (expérimental).</strong> Note distincte pour les médias potentiellement inventés, à partir de B02, B03, B04 (et D02 à terme), jamais de B01 ni B05. Un dossier S8 exige au moins deux familles d’indices. Il n’écrase rien du score.</p>
              <p style={{ margin: 0 }}><strong style={{ color: 'var(--texte)' }}>Priorisation des indices coûteux (P, expérimental).</strong> Quand elle est activée, B04 et B05 ne tournent que sur un budget de candidats ; les autres restent « non calculé », jamais négatifs.</p>
            </div>
          </div>
        </div>
        <div className="colonne">
          <div className="panneau" style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <h2>Quatre statuts, jamais confondus, et un cas affiché à part</h2>
            {[['calculé', 'l’indice a trouvé un signal.'], ['absent', 'l’indice a tourné sans rien trouver.'], ['non_calculé', 'il n’a pas tourné (filtré, entrée manquante, module non disponible).'], ['erreur', 'il a échoué ; le score continue sans lui.']].map(([s, t]) => (
              <div key={s} style={{ fontSize: 13, color: 'var(--texte-2)' }}><strong style={{ color: ton(s).fg }}>{ton(s).g} {LIBELLE_STATUT_INDICE[s]}</strong> : {t}</div>
            ))}
            <div style={{ fontSize: 13, color: 'var(--texte-2)' }}><strong style={{ color: ton('différé').fg }}>{ton('différé').g} {LIBELLE_STATUT_INDICE['différé']}</strong> : cas particulier de « non calculé » affiché à part : l’indice coûteux (B04, B05) a été reporté par la priorisation P, faute de budget.</div>
            <p style={{ margin: '4px 0 0', fontSize: 12.5, color: 'var(--texte-3)' }}>Seul « Calculé, négatif » est un résultat négatif. Une preuve manquante ou différée n’est jamais une preuve négative. « Différé par P » n’est pas un statut du contrat : c’est un « non calculé » dont la raison est la priorisation.</p>
          </div>
          <div className="panneau" style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
            <h2>Revue humaine</h2>
            {DECISIONS.map((d) => <div key={d} style={{ fontSize: 13, color: 'var(--texte-2)' }}><strong style={{ color: ton(d).fg }}>{ton(d).g} {libelleStatut(d)}</strong> : {DEFINITION_DECISION[d]}</div>)}
            <p style={{ margin: '4px 0 0', fontSize: 12.5, color: 'var(--texte-3)' }}>Ces qualifications sont des décisions humaines. Un indice signale une piste, une alerte levée demande un examen : ni l’un ni l’autre ne vaut « confirmé ».</p>
          </div>
          <div className="panneau" style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 6 }}>
            <h2>Limites</h2>
            <ul style={{ margin: 0, paddingLeft: 18, fontSize: 13, color: 'var(--texte-2)', display: 'flex', flexDirection: 'column', gap: 4 }}>
              <li>Le score est une priorité d’examen, pas une probabilité calibrée.</li>
              <li>Aucune performance de détection (précision, rappel, faux positifs) n’est revendiquée à ce stade.</li>
              <li>Pas d’enrichissement RDAP ni DNS : bureau d’enregistrement, hébergeur et adresses IP ne sont pas collectés.</li>
              <li>Le second axe S8 et la priorisation P sont expérimentaux et désactivés par défaut.</li>
            </ul>
          </div>
        </div>
      </div>
    </section>
  )
}
