// Périmètre des données servies (vue d'ensemble) : distingue le volume ANALYSÉ par le pipeline, le volume
// DISPONIBLE dans l'interface, le périmètre RETENU pour les investigations, les alertes S7, les dossiers S8 et la
// priorisation P V2 (candidats sélectionnés ≠ analyses effectivement exécutées). Source : manifeste écrit par
// preparer_perimetre.py à partir des journaux et sorties du pipeline ; les KPI de l'API ne sont pas modifiés.
import { nombre } from './commun.jsx'

const n = (v) => (v == null ? '—' : nombre(v))

function LigneP({ libelle, p }) {
  if (!p) return null
  const pops = Object.entries(p.differes_par_population ?? {}).map(([k, v]) => `${k} ${nombre(v)}`).join(', ')
  return (
    <tr>
      <td>{libelle}</td>
      <td className="mono" style={{ textAlign: 'right' }}>{n(p.retenus)}</td>
      <td className="mono" style={{ textAlign: 'right' }}>{n(p.selectionnes)}</td>
      <td className="mono" style={{ textAlign: 'right' }}>{n(p.differes)}{pops && <div className="discret" style={{ fontSize: 11.5, fontFamily: 'var(--sans)' }}>{pops}</div>}</td>
      <td className="mono" style={{ textAlign: 'right', color: p.analyses_executees ? 'var(--texte)' : 'var(--ambre-fonce)', fontWeight: 600 }}>{n(p.analyses_executees)}</td>
    </tr>
  )
}

export default function Perimetre({ manifeste, servisApi }) {
  const ps = manifeste?.passages ?? []
  if (!ps.length) return null
  const tot = (k) => ps.reduce((s, p) => s + (p[k] ?? 0), 0)
  return (
    <div className="panneau" style={{ borderTop: '4px solid var(--marine)' }}>
      <div className="panneau-tete">
        <h2>Périmètre des données <span className="panneau-sous" style={{ display: 'inline' }}>· ce que le pipeline a analysé, ce que l’interface affiche</span></h2>
        <span className="discret" style={{ fontSize: 12.5 }}>source : journaux et sorties du pipeline</span>
      </div>
      <div style={{ overflowX: 'auto' }}>
        <table className="tableau-simple">
          <thead>
            <tr>
              <th>Passage du pipeline</th>
              <th style={{ textAlign: 'right' }}>Analysés par le pipeline</th>
              <th style={{ textAlign: 'right' }}>Retenus pour investigation</th>
              <th style={{ textAlign: 'right' }}>Disponibles dans l’interface</th>
              <th style={{ textAlign: 'right' }}>Alertes S7</th>
              <th style={{ textAlign: 'right' }}>Dossiers S8</th>
            </tr>
          </thead>
          <tbody>
            {ps.map((p) => (
              <tr key={p.run_id}>
                <td>
                  <strong>{p.passage}</strong>
                  <div className="mono discret" style={{ fontSize: 11.5 }}>{p.sources.join(' · ')}</div>
                  <div className="discret" style={{ fontSize: 11.5 }}>{p.versions?.score} · calculé le {p.calcule?.slice(0, 16).replace('T', ' ')} UTC · {nombre(Math.round(p.duree_s))} s</div>
                </td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(p.candidats_analyses)}<div className="discret" style={{ fontSize: 11.5, fontFamily: 'var(--sans)' }}>{n(p.noms_lus)} noms lus</div></td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(p.retenus_indices_couteux)}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(p.candidats_servis_interface)}<div className="discret" style={{ fontSize: 11.5, fontFamily: 'var(--sans)' }}>{p.perimetre}</div></td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(p.alertes_s7_levees)}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(p.dossiers_s8)}<div className="discret" style={{ fontSize: 11.5, fontFamily: 'var(--sans)' }}>{n(p.notes_s8)} notes</div></td>
              </tr>
            ))}
            {ps.length > 1 && (
              <tr style={{ fontWeight: 700 }}>
                <td>Total (somme des passages)</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(tot('candidats_analyses'))}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(tot('retenus_indices_couteux'))}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(tot('candidats_servis_interface'))}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(tot('alertes_s7_levees'))}</td>
                <td className="mono" style={{ textAlign: 'right' }}>{n(tot('dossiers_s8'))}</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
      <div style={{ padding: 'var(--e3) var(--e4)', borderTop: '1px solid var(--bord)' }}>
        <h3 style={{ margin: '0 0 var(--e2)', fontSize: 14 }}>Priorisation P V2 des indices coûteux</h3>
        <table className="tableau-simple">
          <thead><tr><th>Passage · indice</th><th style={{ textAlign: 'right' }}>Retenus</th><th style={{ textAlign: 'right' }}>Sélectionnés par P</th><th style={{ textAlign: 'right' }}>Différés par P</th><th style={{ textAlign: 'right' }}>Analyses exécutées</th></tr></thead>
          <tbody>
            {ps.flatMap((p) => [
              <LigneP key={`${p.run_id}-c`} libelle={`${p.passage} · B04 contenu`} p={p.p_v2?.contenu} />,
              <LigneP key={`${p.run_id}-v`} libelle={`${p.passage} · B05 visuel`} p={p.p_v2?.visuel} />,
            ])}
          </tbody>
        </table>
      </div>
      <p className="panneau-pied">
        Les KPI ci-dessus et la file portent sur les {n(servisApi)} domaines distincts disponibles dans l’interface{servisApi != null && servisApi !== tot('candidats_servis_interface') ? ` (${n(tot('candidats_servis_interface') - servisApi)} domaine(s) présent(s) dans deux passages n’y forment qu’une ligne)` : ''}. Le pipeline en a analysé {n(tot('candidats_analyses'))} :
        les autres, tous « négatif » ou « non calculé » pour chaque indice rapide, ne sont pas chargés dans l’interface. « Sélectionné par P » n’est pas une analyse :
        une analyse est exécutée seulement si l’indice a pu tourner (corpus RSS pour B04, capture autorisée pour B05).
      </p>
    </div>
  )
}
