// E05 : vue infrastructure d'un domaine, dans la fiche. Sépare ce qui est observé (journaux de certificats,
// liste Afnic), documenté (sources tierces : non branchées) et inféré (groupes calculés par l'indice B03).
// L'interface ne calcule rien : elle relit les observations du candidat et les détails de l'Evidence « infra ».
import { dateLisible, libelleSource, neutraliser, neutraliserTexte } from './commun.jsx'

function Certificats({ observations }) {
  // Un certificat (émetteur + série) peut couvrir plusieurs noms d'hôte : une ligne par certificat.
  const parCertificat = new Map()
  for (const o of observations) {
    if (!o.certificat?.serie) continue
    const cle = `${o.certificat.emetteur}|${o.certificat.serie}`
    const ligne = parCertificat.get(cle) ?? { ...o.certificat, noms: new Set(), vu_le: o.observe_le }
    ligne.noms.add(o.nom_hote)
    if (o.observe_le < ligne.vu_le) ligne.vu_le = o.observe_le
    parCertificat.set(cle, ligne)
  }
  if (parCertificat.size === 0) return <p className="meta">Aucun certificat observé pour ce domaine.</p>
  return (
    <table>
      <thead><tr><th>Autorité de certification</th><th>Numéro de série</th><th>Valide dès</th><th>Noms couverts</th><th>Vu le</th></tr></thead>
      <tbody>
        {[...parCertificat.values()].map((c) => (
          <tr key={`${c.emetteur}|${c.serie}`}>
            <td>{c.emetteur ?? '—'}</td>
            <td><small>{c.serie}</small></td>
            <td className="nowrap">{dateLisible(c.valide_des)}</td>
            <td className="domaine">{[...c.noms].map(neutraliser).join(', ')}</td>
            <td className="nowrap">{dateLisible(c.vu_le)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Preuve({ p }) {
  const domaines = Object.entries(p.vus ?? {})
    .map(([d, vu]) => `${neutraliser(d)} (${dateLisible(vu)})`).join(', ')
  if (p.fait === 'certificat_partage') {
    return <li>Même certificat (série <small>{p.serie}</small>, {p.emetteur}) que : <span className="domaine">{domaines}</span></li>
  }
  if (p.fait === 'meme_etiquette') {
    const rafale = p.ecart_minimal_minutes != null && p.ecart_minimal_minutes <= 60
    return (
      <li>
        Même nom « {p.etiquette} » sur d'autres extensions : <span className="domaine">{domaines}</span>
        {p.ecart_minimal_minutes != null && <> · écart minimal {p.ecart_minimal_minutes} min{rafale && <strong> (rafale)</strong>}</>}
      </li>
    )
  }
  return <li>{p.fait}</li>
}

export default function Infrastructure({ candidat, evidence, domainesLies, onNaviguer }) {
  const infra = evidence.find((e) => e.indice === 'infra')
  const preuves = infra?.details?.preuves ?? []
  return (
    <>
      <h3>Infrastructure</h3>

      <h4>Observé <span className="carte-origine">· vu par eidolon dans les flux collectés</span></h4>
      {candidat ? (
        <>
          <Certificats observations={candidat.observations} />
          <p className="meta">
            Sources : {[...new Set(candidat.observations.map((o) => libelleSource(o.source)))].join(', ')}.
          </p>
        </>
      ) : <p className="erreur">Candidat introuvable dans les données.</p>}

      <h4>Documenté <span className="carte-origine">· déclaré par une source tierce</span></h4>
      <p className="meta">
        Bureau d'enregistrement, hébergeur, serveurs de noms : non collectés (pas de RDAP ni de DNS dans cette version).
      </p>

      <h4>Inféré <span className="carte-origine">· calculé par l'indice d'infrastructure, à vérifier</span></h4>
      {!infra ? <p className="meta">Indice d'infrastructure absent de cette alerte.</p>
        : infra.statut === 'non_calculé' || infra.statut === 'erreur' ? <p className="meta">{infra.explication ? neutraliserTexte(infra.explication) : 'Non calculé.'}</p>
          : preuves.length === 0 ? <p className="meta">{infra.explication ? neutraliserTexte(infra.explication) : 'Aucun lien trouvé.'}</p> : (
            <ul>{preuves.map((p, i) => <Preuve key={i} p={p} />)}</ul>
          )}
      {infra?.details?.certificats_mutualises > 0 && (
        <p className="meta">{infra.details.certificats_mutualises} certificat(s) d'hébergeur partagé(s) par de nombreux domaines : ignoré(s).</p>
      )}
      {domainesLies.length > 0 && (
        <>
          <p>Domaines liés ({infra?.details?.nb_lies ?? domainesLies.length}) :</p>
          <ul className="domaines-lies">
            {domainesLies.map((l) => (
              <li key={l.id_candidat}>
                <span className="domaine">{neutraliser(l.domaine)}</span>{' '}
                {l.id_alerte
                  ? <button onClick={() => onNaviguer(l.id_alerte)}>Ouvrir sa fiche</button>
                  : <small className="meta">(pas d'alerte)</small>}
              </li>
            ))}
          </ul>
        </>
      )}
    </>
  )
}
