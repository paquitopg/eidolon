// Sources de données : d'où viennent les informations affichées, et ce qu'elles permettent ou non de
// conclure. Page documentaire : l'API n'expose pas l'état de collecte en direct.
const FLUX = [
  ['CertStream (Certificate Transparency)', 'Certificats TLS publiés en temps réel : noms d’hôte, émetteur, numéro de série. Permet de voir un domaine avant que son site soit en ligne.', 'Heure de réception, précision à la seconde. Ce n’est pas la date d’enregistrement du domaine.', 'certstream'],
  ['crt.sh (Certificate Transparency)', 'Historique des certificats, interrogé a posteriori.', 'Précision variable selon l’enregistrement.', 'crtsh'],
  ['Afnic — liste quotidienne', 'Domaines en .fr créés la veille.', 'Date de publication du fichier, précision au jour. Création à J-1.', 'afnic_quotidien'],
  ['Afnic — liste mensuelle', 'Domaines en .fr, publication mensuelle.', 'Précision au jour, délai de publication.', 'afnic_mensuel'],
]

const REFERENTIELS = [
  ['Médias de référence', 'Domaines des médias reconnus (CPPAP), désignés par le préfixe dom: dans les indices.', 'Servent de cibles aux indices : ne sont jamais traités comme des négatifs vérifiés.'],
  ['Institutions publiques', 'Domaines d’institutions, de partis et d’organismes publics (A05), préfixe inst:.', 'Liste sourcée et datée ; couverture à compléter.'],
  ['Corpus RSS des médias de référence', 'Titres d’articles récents de médias de référence (A08), comparés par l’indice de contenu (B04).', 'Conservation à valider dans le cadre F02.'],
  ['Banque de logos', 'Logos et favicons des médias et institutions de référence (A09), comparés par l’indice visuel (B05).', 'Captures de sites désactivées par défaut (cadre F02).'],
]

export default function Sources() {
  return (
    <section className="page">
      <div className="page-tete">
        <div>
          <div className="fil">Documentation <span aria-hidden="true">›</span> Sources de données</div>
          <h1 className="titre-page">Sources de données</h1>
          <p className="sous-titre">D’où viennent les informations affichées, et ce qu’elles permettent ou non de conclure.</p>
        </div>
      </div>
      <div className="panneau">
        <div className="panneau-tete"><h2>Flux d’observation</h2><span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>Statut de collecte en direct non exposé par l’API : informations documentées</span></div>
        <table className="tableau-simple" style={{ fontSize: 13.5 }}>
          <thead><tr><th style={{ paddingLeft: 18, width: '20%' }}>Source</th><th style={{ width: '34%' }}>Ce qu’elle fournit</th><th style={{ width: '30%' }}>Limites</th><th>Identifiant</th></tr></thead>
          <tbody>
            {FLUX.map(([nom, fournit, limites, id]) => (
              <tr key={id}>
                <td style={{ paddingLeft: 18, fontWeight: 600 }}>{nom}</td><td>{fournit}</td><td style={{ color: 'var(--texte-2)' }}>{limites}</td><td className="mono" style={{ fontSize: 12.5 }}>{id}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="panneau">
        <div className="panneau-tete"><h2>Référentiels légitimes</h2><span style={{ fontSize: 12.5, color: 'var(--texte-3)' }}>Versions enregistrées avec chaque alerte (champ versions)</span></div>
        <table className="tableau-simple" style={{ fontSize: 13.5 }}>
          <thead><tr><th style={{ paddingLeft: 18, width: '24%' }}>Référentiel</th><th style={{ width: '44%' }}>Contenu et usage</th><th>Précautions</th></tr></thead>
          <tbody>
            {REFERENTIELS.map(([nom, usage, limite]) => (
              <tr key={nom}><td style={{ paddingLeft: 18, fontWeight: 600 }}>{nom}</td><td>{usage}</td><td style={{ color: 'var(--texte-2)' }}>{limite}</td></tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="grille-2">
        <div className="panneau" style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h2>Vérité terrain (évaluation seulement)</h2>
          <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}>Les étiquettes RRN, CopyCop ou Portal Kombat ne figurent dans aucun champ lu par les indices ou le score. Elles servent uniquement aux tests et à l’évaluation.</p>
        </div>
        <div className="panneau" style={{ padding: 'var(--e4)', display: 'flex', flexDirection: 'column', gap: 8 }}>
          <h2>Données fictives</h2>
          <p style={{ margin: 0, fontSize: 13.5, color: 'var(--texte-2)' }}>Chaque enregistrement porte sa provenance (réel ou fictif, avec une note). Une ligne est marquée <span className="fictif">fictif</span> dès qu’un de ses enregistrements l’est. Les exemples du contrat (fixtures) sont en partie fictifs ; le graphe de coordination (E06) n’affiche que des données fictives.</p>
        </div>
      </div>
    </section>
  )
}
