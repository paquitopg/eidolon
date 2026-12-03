#!/usr/bin/env bash
# Copie des données collectées vers le S3 SSPCloud, toutes les 15 min (jamais de suppression côté S3,
# sauf pour le corpus RSS, purgé après 7 jours : voir docs/conformite-cnil.md).
# Les heures certstream fermées sont DÉPLACÉES (supprimées en local après envoi réussi) : ~1-3 Go/jour.
# Usage : setsid nohup scripts/sync_s3.sh > data/sync_s3.log 2>&1 < /dev/null &
# Identifiants : ceux du service Onyxia (AWS_*), à renouveler quand ils expirent.
set -u
cd "$(dirname "$0")/.."
DEST="${EIDOLON_S3:-s3://paquitop/eidolon}"
S3="--endpoint-url https://${AWS_S3_ENDPOINT}"

jour_afnic=""
# Corpus RSS (A08) : titres et chapôs de presse, à NE PAS republier : préfixe privé, hors de eidolon/
# (seul eidolon/* est lisible en anonyme). Miroir exact du local, purge de 7 jours comprise.
PRIVE="${EIDOLON_S3_PRIVE:-s3://paquitop/eidolon-prive}"
while true; do
  date -u +"%FT%TZ sync"
  # Afnic : une fois par jour (la liste de la veille et un éventuel nouveau fichier mensuel).
  if [ "$(date -u +%F)" != "$jour_afnic" ]; then
    python3 scripts/archiver_afnic.py 3 && jour_afnic=$(date -u +%F) || echo "ÉCHEC archive Afnic"
  fi
  if [ -d data/afnic ]; then
    aws s3 sync data/afnic "$DEST/afnic" $S3 --only-show-errors --exclude "*.tmp" || echo "ÉCHEC sync afnic"
  fi
  # L'heure en cours est ouverte par l'enregistreur, et la précédente peut l'être encore
  # quelques secondes après le changement d'heure : on ne déplace que les plus anciennes.
  heure=$(date -u +%Y-%m-%d/%H)
  precedente=$(date -u -d '1 hour ago' +%Y-%m-%d/%H)
  if [ -d data/certstream ]; then
    aws s3 mv data/certstream "$DEST/certstream" --recursive $S3 --only-show-errors \
      --exclude "$heure.*" --exclude "$precedente.*" || echo "ÉCHEC envoi certstream"
  fi
  python3 scripts/archiver_rss.py > /dev/null || echo "ÉCHEC archive RSS"
  if [ -d data/rss ]; then
    # `--delete` (purge 7 jours, miroir exact) SEULEMENT sur le collecteur désigné, qui accumule la
    # fenêtre de 7 jours. Ailleurs, archiver_rss.py n'écrit que le jour courant : un miroir --delete
    # effacerait les 6 jours précédents du S3 privé (dont dépend make demo-preparer). Par défaut :
    # envoi seul, jamais d'effacement. Le collecteur exporte EIDOLON_RSS_COLLECTEUR=1.
    PURGE_RSS=""
    [ "${EIDOLON_RSS_COLLECTEUR:-}" = "1" ] && PURGE_RSS="--delete"
    aws s3 sync data/rss "$PRIVE/rss" $S3 --only-show-errors $PURGE_RSS --exclude "*.tmp" || echo "ÉCHEC sync rss"
  fi
  if [ -d data/crtsh ]; then
    aws s3 sync data/crtsh "$DEST/crtsh" $S3 --only-show-errors --exclude "*.tmp" || echo "ÉCHEC sync crtsh"
  fi
  if [ -f data/rrn_certificats.csv ]; then
    aws s3 cp data/rrn_certificats.csv "$DEST/" $S3 --only-show-errors || echo "ÉCHEC copie résumé"
  fi
  sleep 900
done
