# ADR 0015 — Observabilité des nodes et gouvernance du réseau

Milestone : https://github.com/Silicium-Project/v1/milestone/1

## Objectif

Depuis `/gouvernance`, relier les nodes, leurs connexions et leurs ressources à la
chronologie d'un job, fragment et tentative. Conserver la distinction entre acteur,
observateur, déclaration signée et confirmation sur la chaîne.

## Contrat de collecte

`POST /v1/observability/batches` reçoit une enveloppe contenant `node`, `payload`
(les octets JSON exacts sous forme de chaîne) et `signature` Ed25519 hexadécimale.
Le domaine signé est `sil/v1/observability\n`, suivi des octets du payload.

Le payload versionné contient :

- `schema = 1`, `network`, `boot`, `sequence`, `at_ms` ;
- `snapshot` : rapport worker, ressources, version et commit de compilation ;
- `peers` : présences, clés liées, chemins, RTT, scores et débits observés ;
- `events` : séquence, boot, UTC, temps monotone, acteur, job, fragment,
  tentative, identifiant de l'événement et parent, durée et détails structurés ;
- `lost` : pertes connues de la session.

La liaison d'une machine à un compte n'est pas nécessaire. Une signature prouve
l'origine d'un rapport, pas la vérité du CPU déclaré ni l'appartenance autorisée
au réseau. Les identités restent présentées comme déclarantes.

Bornes : 512 Kio par requête, 256 événements maximum par enveloppe, 1 024 pairs
par snapshot, 4 096 identités déclarantes dans la fenêtre retenue. Les routes
restent soumises aux limiteurs HTTP existants. Un node conserve ses données
lorsqu'un rapport n'est pas acquitté.

## Journal local et reprise

Le thread producteur enfile les événements sans attendre le réseau. Un thread de
journalisation écrit les fichiers par renommage atomique et synchronisation disque.
La file mémoire est bornée à 1 024 événements ; le répertoire est borné à 8 192
entrées. Une saturation ou une erreur d'écriture incrémente le compteur de pertes.

Toutes les dix secondes, le node prépare un lot persistant signé avant l'envoi.
Il reprend d'abord les lots antérieurs ; un acquittement `persisted: true` n'est
renvoyé qu'après commit SQLite. Les événements locaux correspondants sont alors
supprimés. Les réémissions sont dédupliquées par `(node, boot, sequence)` ; un
contenu différent à la même position est refusé.

Un marqueur de session persisté permet de signaler un arrêt non propre. L'arrêt
normal attend la vidange du journal. Les événements encore en mémoire au moment
d'un arrêt brutal peuvent être perdus : cette incertitude ne doit pas être
présentée comme une couverture complète. Les débuts d'étape sans fin et les
observations des pairs restent des indices indépendants.

Les réémissions hors ligne jusqu'à trente jours sont admises ; le futur est borné
à cinq minutes. Les horloges monotones mesurent les durées locales. L'heure
observée et l'heure reçue restent distinctes ; elles ne prouvent pas, seules,
un ordre global parfait entre machines.

## Événements instrumentés

- Événements acceptés du journal : publication, claim, renouvellement, abandon,
  soumission, offre de vérification, attestation, finalisation et annulation.
- Début et fin d'exécution, calcul et vérification, avec durées et échecs.
- Refus de claim avec raison, selon la déduplication existante.
- Connexions, déconnexions, chemins direct/relais et tentatives de transfert.
- Début et fin des appels de chaîne : escrow, slot, réputation, soumission,
  pénalité et état de transaction. Les secrets d'endpoint ne sont pas collectés.
- Démarrage et arrêt du node.

Les valeurs de réputation locale, dérivée, preuves, scopes de confiance et capacité
sont conservées dans le snapshot. La lecture on-chain distingue `pending`, `valid`,
`absent`, `rpc_error` et `stale`, en conservant la dernière valeur connue en erreur.

## Stockage et accès opérateur

Une base SQLite séparée évite de recopier la télémétrie à chaque mutation d'un
compte. Par défaut : `<SIL_API_STORE>.observations`. Le chemin est configurable
par `SIL_API_GOVERNANCE_STORE`.

`GET /v1/governance?from=<UTC ms>&to=<UTC ms>` exige un bearer opérateur distinct
et renvoie une fenêtre de 24 heures maximum, plafonnée à 2 000 rapports. Une
fenêtre tronquée est signalée dans l'API et dans le site. Les rapports détaillés
sont retenus trente jours. Cette première implémentation ne dispose pas encore
de séries agrégées sur 90 jours ni d'une pagination exhaustive par tâche.

Configurer `SIL_API_NETWORK_ID` et `SIL_API_GOVERNANCE_TOKEN_SHA256` (empreinte
hexadécimale SHA-256 du bearer), ou un bearer dédié via
`SIL_API_GOVERNANCE_TOKEN`. Une configuration sans jeton refuse la lecture.
Le jeton de contrôle du node n'est pas réutilisé dans le navigateur.

En dev, le workflow fournit seulement l'empreinte du secret d'environnement
`SIL_GOVERNANCE_OPERATOR_TOKEN` à l'unité. Le site conserve le bearer uniquement
en mémoire et l'efface à la fermeture de l'accès. Aucune donnée détaillée n'est
accessible publiquement sans cette authentification.

Le VPS dev envoie vers `http://127.0.0.1:8081`. Les clients dev utilisent l'URL
de télémétrie configurée, sinon `https://dev.siliciumlabs.org`.
`SIL_OBSERVABILITY_URL` permet une adresse explicite.

## Page de gouvernance

- Graphe des observations orientées, chemins relayés, présence et silence.
- Sélection au clavier et à la souris d'un node ou d'une connexion.
- Ressources, historique CPU disponible et réputations séparées dans la fiche.
- Recherche de node/job/événement et chronologie des acteurs et observateurs.
- Filtrage par rôle et état, pause, période et relecture temporelle.
- Export de la fenêtre, compteurs de pertes et trous de séquence visibles.
- Liste accessible des nodes ; graphe limité à 100 nodes avec avertissement.

Le graphe représente les observations disponibles, pas un inventaire omniscient.
Les nodes anciens ou non mis à jour restent sans télémétrie. La vue consolidée ne
remplace pas les règles du protocole et ne prend aucune décision d'allocation.

## Qualification

Le workflow `governance` vérifie Go (`vet`, tests avec détecteur de courses), le
site (types, tests et build), Playwright contre une vraie API et SQLite, puis un
job entre trois vrais nodes avec collecteur Go et reprise d'un envoi échoué.
Un second scénario vérifie la reprise après redémarrage du node.

Les tests du collecteur couvrent notamment signatures, altération, anti-rejeu,
conflits de séquence, persistance, concurrence, rétention, base pleine, horloges,
backlog et refus d'accès. Playwright couvre graphe, chronologie, relecture,
clavier, mobile, non-persistance du secret et contrôles WCAG A/AA.

Les tests Playwright déployés utilisent `E2E_DEPLOYED=1`, `E2E_BASE_URL` et
`GOVERNANCE_E2E_TOKEN`. Pour un tunnel HTTPS local, `E2E_HOST_HEADER` et
`E2E_INSECURE_TLS=1` permettent le contrôle du site dev à travers SSH.

La campagne réseau existante teste déjà perte de worker, vérificateur silencieux,
reconnexion tardive et erreurs de chaîne simulées. Ce sont des scénarios de tests,
pas des preuves d'une panne réellement injectée sur le VPS.

La dette de taille de fichiers antérieure est suivie par l'issue #13. Les alertes
externes, la surveillance indépendante du collecteur, les agrégats longs, le
budget de charge à grande échelle et les scénarios de panne non exécutés restent
des critères ouverts de la milestone ; un déploiement du socle ne les clôt pas.
