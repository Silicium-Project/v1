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
`absent`, `rpc_error`, `stale` et `not_configured`, en conservant la dernière valeur connue en erreur.

## Stockage et accès opérateur

Une base SQLite séparée évite de recopier la télémétrie à chaque mutation d'un
compte. Par défaut : `<SIL_API_STORE>.observations`. Le chemin est configurable
par `SIL_API_GOVERNANCE_STORE`.

`GET /v1/governance?from=<UTC ms>&to=<UTC ms>` fournit une fenêtre de
24 heures maximum, plafonnée à 2 000 rapports. `match=<identifiant exact>` permet
une recherche indexée par node, job, acteur ou type sur trente jours. L'inventaire
des derniers rapports est séparé : un node silencieux ne disparaît pas simplement
parce que les rapports récents ont rempli la fenêtre. Les réponses sont bornées
à 16 Mio par ensemble de rapports et indiquent leur troncature.

Les détails sont retenus trente jours. Des agrégats horaires CPU/RAM pondérés
restent disponibles jusqu'à quatre-vingt-dix jours. La route protégée
`/v1/governance/evidence?node=...&boot=...&sequence=...` exporte les octets du
rapport et la signature d'origine, sans reconstruire le JSON signé.

En dev, `SIL_API_GOVERNANCE_ACCESS=dev_vpn` et `SIL_API_NETWORK_ID=dev`
remplacent le bearer opérateur. L'adresse TCP source doit appartenir à
`10.77.0.0/24`. Seul un proxy sur loopback peut fournir une adresse via un unique
`X-Real-IP`, que Caddy remplace par `{remote_host}`. Une requête locale sans cette
provenance, une source extérieure, un en-tête multiple ou malformé sont refusés.
Un ancien bearer ne contourne jamais cette règle. Tous les membres du VPN dev
peuvent lire cette vue ; ce mode n'implémente pas de rôles individuels par membre.
La configuration refuse ce mode pour un autre environnement.

Le site ouvre automatiquement le graphe lorsqu'il reçoit une réponse autorisée.
Aucun bearer opérateur n'est demandé ou stocké en mode VPN. Une perte d'autorisation
vide les données affichées ; fermer la vue efface aussi l'état local. Les réponses
protégées sont `no-store`. Les autres environnements conservent le mécanisme
opérateur existant et ne deviennent pas accessibles par simple présence sur un VPN.
Les clés des nodes restent nécessaires pour signer les rapports collectés.

Le VPS dev envoie vers `http://127.0.0.1:8081`. Les clients dev utilisent l'URL
de télémétrie configurée, sinon `https://dev.siliciumlabs.org`.
`SIL_OBSERVABILITY_URL` permet une adresse explicite.

## Page de gouvernance

- Graphe des observations orientées, chemins relayés, présence et silence.
- Sélection au clavier et à la souris d'un node ou d'une connexion.
- Ressources, historique CPU disponible et réputations séparées dans la fiche.
- Recherche de node/job/événement et chronologie des acteurs et observateurs,
  paginée par 50 événements ; changer de page met la vue en pause sans tronquer
  les événements exportés ni modifier les identifiants des preuves.
- Filtrage par rôle et état, pause, période et relecture temporelle.
- Export de la fenêtre, compteurs de pertes et trous de séquence visibles.
- Regroupement des grands graphes sans perdre les membres ; ouverture et pagination
  par groupes de 100 nodes, liste accessible et conservation de la sélection.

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
`E2E_DEPLOYED_VPN=1` pour le mode VPN, ou `GOVERNANCE_E2E_TOKEN` pour
les environnements utilisant encore un bearer. `E2E_PROXY=socks5://127.0.0.1:18080`
permet un accès par tunnel SSH. `E2E_INSECURE_TLS=1` sert uniquement aux
qualifications explicites de l’ancien endpoint à certificat interne ; cela ne
qualifie pas le certificat du nouveau domaine.

La campagne réseau existante teste déjà perte de worker, vérificateur silencieux,
reconnexion tardive et erreurs de chaîne simulées. Ce sont des scénarios de tests,
pas des preuves d'une panne réellement injectée sur le VPS.

Le watchdog systemd du collecteur dépend d'une lecture SQLite bornée réussie ;
il ne remplace pas une surveillance externe du VPS. La qualification de charge
navigateur utilise 503 identités synthétiques signées, et non 503 machines réelles.
Les tests VPN utilisent deux proxys locaux représentant des sources autorisées et
refusées ; la qualification déployée doit ensuite vérifier le Caddy réel.

## Disponibilité des ressources du processus

Les snapshots ajoutent RSS, mémoire virtuelle, swap et I/O cumulées du processus,
ainsi qu'un état de disponibilité. Sous Linux, les octets de stockage proviennent
de `/proc/self/io` : ils excluent les lectures satisfaites depuis le cache mémoire.
Sur les autres systèmes pris en charge, la source est `sysinfo_process` et conserve
la sémantique des compteurs de l'OS. Les débits utilisent un intervalle monotone
d'au moins une seconde ; le premier échantillon, une indisponibilité et une remise
à zéro du compteur ne sont pas présentés comme un débit nul. Un échantillon réutilisé
conserve sa date réelle. Une ancienne version est marquée « non collecté » dans le
site. Ces valeurs concernent le processus, pas une attribution comptable par tâche.

La milestone reste ouverte tant que les critères non exécutés ne sont pas établis,
notamment la couverture des clients physiques, la qualification du nouveau domaine,
la supervision externe et les scénarios de panne restants. Une CI verte ne vaut pas
validation d'un chemin qui n'a pas été testé sur l'environnement déployé.

La livraison applique aussi le contrôle de dépendances avant déploiement. Le garde
crypto qualifie les versions et le compilateur utilisés par les composants et la
chaîne, et les mêmes exceptions documentées s'appliquent à deny et audit. La
qualification ne couvre pas les compilations personnalisées hors de ces conditions.
