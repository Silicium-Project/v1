# Rapport d'écart : projet Silicium contre le Technical Track « Tech 5 » (EIP 2026/2027)

Date de l'audit : 17 décembre 2026. Source des exigences : « EIP Student Guide, Technical Track, Tech 5 » (9 pages).
Périmètre audité : les dépôts de l'organisation `Silicium-Project` (`v1`, `v1-network`, `v1-chain`, `v1-api`, `v1-web`,
`v1-desktop`, et les anciens `Workbench`, `Network`, `FrontEnd`, `BackEnd`, `Solana`, `Integration`, `DesktopApp`), lus sur
GitHub (branche `dev`), plus l'état local du poste.

Légende : **FAIT** = exigence satisfaite avec une preuve ; **PARTIEL** = une partie existe ; **ABSENT** = rien de présent.

---------------------------------------------------------------------------------------------------

## 1. Synthèse

Le guide demande deux choses : **ouvrir** le projet (objectif 1) et **garantir sa qualité** (objectif 2). Il juge sur des
**preuves datées** produites tout au long du trimestre, pas sur l'état final du code.

| | FAIT | PARTIEL | ABSENT | Total |
|---|---|---|---|---|
| Objectif 1 : ouvrir (O1 à O15) | 0 | 7 | 8 | 15 |
| Objectif 2 : qualité (Q1 à Q22) | 4 | 9 | 9 | 22 |
| **Ensemble** | **4** | **16** | **17** | **37** |

**Ce qui est solide (à valoriser en soutenance)**
- Une CI sérieuse sur `v1-network` : règle de taille, format, clippy bloquant, tests, politique de dépendances avec
  liste blanche de licences. Elle a **réellement bloqué des changements** (voir Q14).
- Environ 1 400 tests écrits : 814 en Rust (réseau), 211 en Go (API, avec `-race`), 347 en TypeScript, plus des
  tests de bout en bout (Playwright, qualification multinœud).
- Une documentation technique dense : 18 décisions d'architecture (ADR), 5 pages de sécurité, 4 d'exploitation, 5 pour les
  utilisateurs.
- Aucune fuite de secret trouvée dans l'historique de 6 dépôts (analyse par motifs, voir O7).

**Ce qui bloque le plus**
1. **Aucune licence** sur aucun dépôt, y compris le dépôt public `v1`. Sans licence, personne n'a légalement le droit de
   réutiliser le code.
2. **Les 5 composants qui contiennent le code sont privés.** Aucune contribution externe, aucun test de reproductibilité,
   aucune issue pour débutant n'est possible tant que c'est le cas.
3. **Aucune branche n'est protégée.** « Merges bloqués si la CI échoue » et « pas de merge sans revue d'un autre membre »
   ne sont aujourd'hui que des règles écrites. De plus, `CONTRIBUTING.md` autorise l'inverse (un intégrateur fusionne ses
   propres PR sans seconde revue).
4. **Aucune mesure de couverture, aucune politique de test écrite, aucun journal de dette technique.**
5. **Beaucoup de livrables sont des preuves datées qui ne se rattrapent pas** : appels à contributions, contributions
   externes, revues croisées, test de reproductibilité. Il reste deux semaines de décembre. Voir la section 6.

---------------------------------------------------------------------------------------------------

## 2. Objectif 1 : ouvrir le projet

### O1. Décider quoi ouvrir, et le justifier (échéance : session de septembre) : **ABSENT**
- **Constat.** Le README de `v1` annonce `v1-network` « private (public later) » et les autres composants « private ».
  Aucune note ne dit ce qui est ouvert, ce qui reste fermé, ni pourquoi. Aujourd'hui, seuls `v1` (le méta-dépôt : ADR,
  scripts de déploiement, documentation) et l'ancien `Workbench` sont publics.
- **Écart.** Le guide exige un choix explicite et justifié. Un dépôt public qui ne contient ni le protocole, ni le nœud,
  ni l'API, ni le site ne permet à personne de comprendre ou de reprendre le projet.
- **À faire.** Écrire `docs/eip-tech5/scope.md`. Options à trancher :
  - ouvrir tout (le plus simple pour la reproductibilité et les contributions) ;
  - ouvrir `v1-network` seul, puis le découper : ce workspace Rust compte une quarantaine de crates (`sil-crypto`,
    `sil-codec`, `sil-ledger`, `sil-bayes`, `sil-net`…). Des candidats plausibles à un composant réutilisable, à confirmer
    par l'équipe : la réputation bayésienne (`sil-bayes`, `sil-reputation`), le codec, le ledger signé ;
  - garder fermé ce qui a une valeur commerciale ou sensible (clés de signature, scripts de déploiement privés,
    programme de paiement Solana) et le justifier.

### O2. Licence (échéance : septembre) : **ABSENT** (dépendances : **PARTIEL**)
- **Constat.**
  - Aucun fichier `LICENSE` dans `v1` (public), `v1-network`, `v1-chain`, `v1-api`, `v1-web`, `v1-desktop`.
  - `v1-network` déclare `license = "MIT"` dans son `Cargo.toml` : incohérent avec l'absence de fichier.
  - L'ancien `Workbench` (public) a une licence MIT avec la mention « Copyright (c) 2025 Silicium Project ».
  - `v1-web` est `"private": true` sans licence ; `v1-api` (Go) n'en déclare aucune.
- **Dépendances.** Pour Rust, `deny.toml` impose une liste blanche (MIT, Apache-2.0, BSD, ISC, Zlib, MPL-2.0,
  Unicode, CDLA-Permissive-2.0) vérifiée en CI : aucune dépendance GPL ou AGPL n'y passe. C'est une bonne preuve de
  compatibilité avec une licence permissive. **Rien d'équivalent** pour les dépendances Go (`v1-api`) et npm (`v1-web`),
  ni pour les binaires et modèles embarqués (ONNX Runtime, moteurs wasm, modèles d'embedding).
- **Propriété.** « Savoir qui possède ce qu'on publie » n'est pas traité : titulaire du copyright (l'équipe, l'école, un
  tiers), droits sur les modèles et les assets du site.
- **À faire.**
  1. Choisir une licence et l'expliquer concrètement (ce qu'elle permet et interdit : réutiliser, modifier, embarquer
     dans un produit commercial). MIT/Apache-2.0 si l'objectif est la réutilisation libre ; AGPL-3.0 si l'on veut que les
     services dérivés restent ouverts. Les dépendances actuelles sont compatibles avec les deux sauf la prudence sur
     MPL-2.0 (obligations par fichier).
  2. Ajouter `LICENSE` à la racine de chaque dépôt ouvert, aligner les champs `license` (Cargo, `go.mod`, `package.json`).
  3. Produire `docs/eip-tech5/license-analysis.md` et un inventaire des licences tierces (Rust via `cargo deny list`,
     Go via `go-licenses`, npm via `license-checker`, plus les binaires et modèles à la main).
  4. Étendre la CI : vérification de licences pour Go et npm.
  5. Faire confirmer par l'équipe (et les règles de l'école) qui détient les droits avant toute publication.

### O3. Document d'accueil : **PARTIEL**
- **Constat.** Le README de `v1` (109 lignes) dit ce que fait le projet, liste les composants, explique le clonage, les
  branches, les environnements et le workflow de release. Il y manque : une **démo ou une capture d'écran** (0 image
  dans le README), une section **« ce que le projet ne fait pas »**, et un lien vers un exemple d'usage.
- **À ajouter.** Une capture de la page Réseau ou du tableau de l'application, 3 à 5 lignes de non-objectifs.

### O4. Instructions d'installation : **PARTIEL**
- **Constat.** `docs/user/` (démarrage rapide, application bureau, lancer un nœud, configuration, API) et les README des
  composants existent. `docs/technical/testing.md` donne les commandes de test, ainsi que le piège des moteurs wasm.
- **Écart.** Le guide veut dans un seul endroit : prérequis, étapes, configuration, **variables d'environnement**,
  lancement, tests. Ce n'est pas vérifié de bout en bout, et les composants privés ne peuvent pas être clonés par un tiers.
- **À faire.** Relire ces pages en suivant les étapes sur une machine propre (voir O6), puis compléter.

### O5. Instructions de contribution : **PARTIEL**
- **Constat.** `CONTRIBUTING.md` (50 lignes) fixe les rôles (équipe « integrators »), les branches, les PR atomiques
  (environ 400 lignes), le format des commits (Conventional Commits), le délai de revue (un jour ouvré).
  Il existe un modèle de PR.
- **Écart.** Absent : ce qui sera accepté ou refusé, comment un **inconnu** propose un changement (fork, issue
  d'abord ?), conventions de code par langage, comment lancer les tests avant de proposer. Aucun modèle d'issue dans aucun
  dépôt (0 sur 17 dépôts).
- **À faire.** Compléter `CONTRIBUTING.md`, ajouter `.github/ISSUE_TEMPLATE/` (bug, amélioration, tâche débutant),
  ajouter `CODE_OF_CONDUCT.md` (il n'existe que dans l'ancien `Workbench`).

### O6. Test de reproductibilité (échéance : fin octobre) : **ABSENT**
- **Constat.** Aucun rapport. De plus, le README reconnaît que les sous-modules privés exigent un accès : **un tiers ne
  peut pas installer le projet à partir de la documentation**.
- **À faire.** Après O1 et O4 : une personne extérieure à l'équipe, une machine propre, la documentation seule.
  Chronométrer, noter les blocages, corriger la documentation, écrire `docs/eip-tech5/reproducibility-report.md` avec
  date, personne, durée, blocages, corrections. À faire dès que possible : ce rapport doit être daté et réel.

### O7. Aucun secret dans le dépôt, historique compris : **PARTIEL** (bon résultat, mal outillé)
- **Constat.**
  - Analyse de tout l'historique (toutes les branches) de `v1`, `v1-network`, `v1-chain`, `v1-api`, `v1-web`,
    `v1-desktop` avec des motifs courants (clés privées PEM, `api-key=`, jetons GitHub, AWS, Slack, `sk-`, Google) : **aucun
    secret réel**. Une seule correspondance, dans `v1-web` (commit `2448594`) : une ligne de test qui écrit un faux en-tête
    PEM pour vérifier que l'outil refuse une clé privée. Ce n'est pas une clé.
  - `.gitignore` et la règle « jamais de clé, graine, jeton, certificat ou `.env` » sont dans `CONTRIBUTING.md`.
    Le fichier `.env.desktop-dev` suivi, seul consulté, ne contient que des variables publiques.
  - Les secrets de déploiement sont dans les secrets GitHub (`DEPLOY_SSH_KEY`, `SIGN_PFX_B64`, `RELEASE_GPG_PRIVATE_KEY`…).
- **Réserves.**
  - L'analyse est par motifs, pas avec un outil dédié, et n'a pas couvert les anciens dépôts (`Workbench`, `Network`,
    `FrontEnd`, `BackEnd`, `Solana`, `v1-archive`…). **Avant de rendre quoi que ce soit public, tout l'historique devient
    public** : il faut scanner tous les dépôts concernés.
  - **Incident réel :** le nœud écrit l'URL de son service Solana, avec la clé d'accès, dans son journal. Une clé Helius s'y
    trouvait et a été collée dans une conversation de travail le 16/12 : à révoquer si ce n'est pas fait.
- **À faire.** Ajouter `gitleaks` (ou équivalent) en CI et en pré-commit, scanner les anciens dépôts, masquer la clé dans
  le journal du nœud, révoquer la clé exposée.

### O8. Issues pour débutants (échéance : fin octobre) : **ABSENT**
- **Constat.** `v1` a 11 issues ouvertes, toutes du même auteur, toutes datées du 29/11, toutes de grosses tâches
  (« observabilité : … », « rollout : … »), **sans aucun label**. Les 5 dépôts composants ont 0 issue. Le guide exige au
  moins 5 issues claires (quoi, où, attendu, critère de réussite), dont 3 accessibles à un nouvel arrivant.
- **Candidats concrets, tirés de l'audit** (à ouvrir une fois les dépôts ouverts) :
  1. *(débutant)* Ajouter une raison à chacun des 30 `#[allow(...)]` sans justification dans `v1-network`.
  2. *(débutant)* Corriger l'alerte CodeQL « missing-workflow-permissions » dans `.github/workflows/ci.yml` ligne 8.
  3. *(débutant)* Ajouter une capture et une section « non-objectifs » au README.
  4. *(débutant)* Unifier la langue des noms d'étapes de CI (français dans `v1-network`, anglais ailleurs).
  5. *(débutant)* Écrire les modèles d'issue.
  6. *(moyen)* Faire exécuter les 85 tests de `v1-desktop` en CI (elle ne vérifie aujourd'hui que le `package.json`).
  7. *(moyen)* Faire exécuter les 26 tests de `v1-chain` en CI (elle ne fait que `cargo check`).
  8. *(moyen)* Ajouter un linter au site (`v1-web` n'a que la vérification de types) et une analyse statique à l'API.
  9. *(moyen)* Mesurer et publier la couverture de test.
- Créer les labels `bug`, `enhancement`, `good first issue`, `documentation`.

### O9. Dire ce qui est ouvert aux propositions et ce qui ne l'est pas : **ABSENT**
- **À faire.** Une section dans `CONTRIBUTING.md` : par exemple, propositions bienvenues sur la documentation, les tests,
  l'interface, les ateliers de calcul ; contrôle gardé par l'équipe sur le protocole de consensus, la réputation, le
  programme de paiement, la sécurité. Avec les raisons.

### O10. Dépôt lisible en trois minutes : **PARTIEL**
- Le README renvoie bien vers le reste et l'arborescence est lisible. **Manque** : labels sur les issues, un dépôt public
  qui contient réellement le code, et une capture.

### O11 à O13. Trouver des contributeurs, accueillir leurs contributions : **ABSENT**
- **Constat.** Aucune trace : pas de liste de lieux (8 à 10 attendus), pas d'appel publié (5 minimum, adaptés à chaque
  lieu, avec preuve datée), pas de relance, pas de journal de suivi. Les contributeurs GitHub se limitent à deux comptes de
  l'équipe ; l'organisation compte trois membres. 0 étoile, 0 fork, 0 observateur. **0 contribution externe** (2 attendues,
  avec échanges complets et remerciements).
- **À faire.** Voir le plan en section 6. Tenir `docs/eip-tech5/outreach-log.md` (où, quand, message, public, réponse) et
  `docs/eip-tech5/contributions.md` (demande, échanges, revue, décision). Ajouter un fichier `CREDITS.md`.
- **Honnêteté.** Ces preuves doivent être réelles. Il ne faut ni antidater ni inventer. Si le résultat est maigre, mieux
  vaut le présenter tel quel, avec ce qui a été tenté.

### O14. Gouvernance et suite : **PARTIEL**
- **Constat.** `CONTRIBUTING.md` définit qui valide (les intégrateurs), qui promeut `dev` vers `main` et publie une
  version. **Manque** : comment trancher un désaccord, ce qui déclenche une version, une **feuille de route publique** dans
  `v1` (`Workbench` en avait une, mais ce dépôt est l'ancien atelier), un **plan après l'EIP** (maintenu par qui, ou
  archivé proprement avec un état des lieux honnête).
- **À faire.** `GOVERNANCE.md`, `ROADMAP.md` (les 11 issues d'observabilité peuvent en être la base une fois labellisées
  et reformulées), `docs/eip-tech5/post-eip-plan.md`.

### O15. Mesurer l'ouverture : **PARTIEL**
- **Constat.** Sur `v1` (14 jours) : 54 vues dont 4 visiteurs uniques ; 1 514 clones dont 193 uniques. Les clones sont
  dominés par la CI et des robots : ils ne mesurent pas l'intérêt. 0 étoile, 0 fork.
- **Attention.** GitHub ne conserve que **14 jours** de trafic. Il faut relever ces chiffres chaque semaine dans
  `docs/eip-tech5/traffic.csv`, dès maintenant.

---------------------------------------------------------------------------------------------------

## 3. Objectif 2 : garantir la qualité

### Q1. Politique de test (échéance : session d'octobre) : **PARTIEL**
- **Constat.** `docs/technical/testing.md` est un tableau de commandes. Il ne dit pas : quel est le **chemin critique**,
  quel type de test couvre quelle partie, ce qui est automatique ou manuel et pourquoi, la **cible de couverture**, les
  conventions (où vivent les tests, comment les nommer, quand les écrire). Conventions de fait observées : tests dans
  `src/tests/`, règle de 300 lignes par fichier appliquée en CI, tests longs lancés seuls (`--ignored`).
- **À faire.** Écrire `docs/eip-tech5/testing-policy.md`. **Proposition à valider** pour le chemin critique : soumettre un
  job, réclamer un fragment, calculer, attester et vérifier, finaliser, régler sur Solana ; plus la validation des messages
  signés du ledger, l'admission réseau, le programme de séquestre. Cible proposée : 80 % sur le chemin critique, 60 % au
  global, à justifier dans la note.

### Q2. Tests automatiques sur le chemin critique, à chaque changement : **PARTIEL**
- **Constat.** `v1-network` (clippy bloquant, 814 tests, tests lancés seuls), `v1-api` (`go test -race`, 211 tests),
  `v1-web` (vérification de types, tests, build) tournent à chaque PR et push. **Trous** : `v1-chain` ne fait que
  `cargo check` (ses 26 tests ne tournent pas en CI) et `v1-desktop` ne valide que `package.json` (ses 85 tests Rust ne
  tournent pas). Constaté le 17/12 : la CI de `v1-desktop` a validé une modification de code Rust en 5 secondes sans le
  compiler. Le workflow `v1/tests.yml` exécute toutefois les suites des composants avant une release.
- **À faire.** Ajouter `cargo test` aux CI de `v1-chain` et `v1-desktop`.

### Q3. Couverture mesurée, avec la part du chemin critique : **ABSENT**
- **Constat.** Aucun outil de couverture dans aucune CI.
- **À faire.** `cargo llvm-cov` pour `v1-network` (en excluant ce qui dépend de wasm si nécessaire), `go test -cover` pour
  `v1-api`, `vitest --coverage` pour `v1-web`. Publier le rapport comme artefact de CI, et calculer la part sur les crates
  du chemin critique (`sil-ledger`, `sil-chain-core`, `sil-attest`, `sil-settlement`, la finalisation de `sil-node`).

### Q4. Au moins un test d'intégration sur un flux complet : **FAIT**
- **Preuves.** Les jobs `multinode` (« vrais nœuds et collecteur multi-langages ») et `functional` de la qualification
  de gouvernance ; les tests de flux de `sil-node` (travail gratuit, observabilité, présence) ; le dossier `e2e` de
  `v1-chain` (10 fichiers) ; Playwright dans `v1-web` (5 fichiers).
- **À faire.** Le citer et le décrire dans la politique de test. Un flux complet vécu le 16/12 : un job a été calculé et
  vérifié de bout en bout entre le PC et le VPS (5 fragments sur 5).

### Q5. Au moins 3 régressions attrapées par les tests, documentées : **PARTIEL**
- **Constat.** La matière existe dans l'historique de CI mais n'est pas rédigée. Candidats tirés des runs en échec sur PR :
  - 09/12, `perf/coordinated-claims` : l'étape **Tests** échoue (puis la règle de taille).
  - 09/12, `chore/pin-claims-test-alone` : la **politique de dépendances** échoue sur une version retirée de `serde`.
  - 09/12, `chore/pin-coordinated-claims` : le job `multinode` échoue.
  - 12 décembre et suivants : la suite du réseau échoue plusieurs fois dans la qualification de `v1`.
  - 30/11, `dcutr-identity-retries` : politique de dépendances.
- **À faire.** Pour chacune : ouvrir le run, identifier ce qui cassait, quel test l'a vu, quand. Écrire
  `docs/eip-tech5/regressions.md`. Je peux préparer ce travail run par run.

### Q6. Valider les données externes et tester les cas invalides : **PARTIEL**
- **Constat.** La section « Validation before relay » de la doc réseau décrit le contrôle avant relais ; l'API a une
  section « Limits » ; 97 fonctions de test portent des noms de rejet (`invalid`, `malformed`, `truncated`, `oversize`…).
  Aucun test à base de fuzzing ou de propriétés (`proptest`, `cargo-fuzz`) : c'est le plus naturel pour un décodeur de
  messages réseau.
- **À faire.** Décrire par entrée externe (messages P2P, API, fichiers de jobs, réponses de la chaîne) ce qui est vérifié,
  ce que fait le système en cas d'invalidité, et le test qui le prouve. Ajouter du fuzzing sur `sil-codec` et le décodage
  des messages.

### Q7. Liste des cas de panne anticipés (système, utilisateur, journaux) : **ABSENT**
- **À faire.** `docs/eip-tech5/failure-cases.md`, un tableau. Cas réels déjà rencontrés : nœud d'amorçage injoignable,
  service Solana en erreur, circuit de relais coupé, ledger corrompu, disque plein, version d'application obsolète.

### Q8. Comportement quand un service dépendant tombe : **PARTIEL**
- **Constat.** Réponses implémentées mais non décrites comme décision : le règlement tient une boîte d'envoi avec reprise et
  attente croissante ; les connexions sont rouvertes avec délai croissant ; un nœud sans chaîne n'annonce plus « peut
  réclamer ».
- **À faire.** Les écrire comme décisions (dégrader, réessayer, s'arrêter) pour chaque dépendance : Solana, nœud
  d'amorçage, API, relais.

### Q9. Au moins 2 scénarios de résilience, attendu contre observé : **PARTIEL**
- **Constat.** Trois scénarios ont été joués mais pas consignés dans le dépôt :
  1. Nœud d'amorçage mort dès le départ : un nœud public devient relais seul, deux postes derrière NAT se joignent (labo à
     deux NAT simulés ; l'ancienne version échoue, la nouvelle réussit).
  2. Nœud d'amorçage coupé en cours de route : les postes continuent de se joindre.
  3. **Incident réel** (14 au 16/12) : la clé du service Solana du nœud de développement était vide. Observé : le nœud
     tournait mais n'annonçait plus « peut réclamer » ; détecté par hasard sur la page Réseau ; réparé le 17/12.
- **Écart.** Les scripts de labo ne sont que sur un poste (hors dépôt) ; il n'existe pas de fiche attendu/observé.
- **À faire.** Verser le labo dans le dépôt (à côté de `infra/podman`) et écrire `docs/eip-tech5/resilience.md`. Ajouter un
  scénario d'entrée malformée et un scénario de charge.

### Q10. Journaux exploitables : **PARTIEL**
- **Constat.** Journaux structurés avec horodatage, niveau et module (`tracing`) ; chaque nœud écrit `node.log`.
- **Défauts constatés.** (a) La clé du service Solana est écrite en clair au démarrage. (b) L'incident du 14 au 16/12
  n'a produit **aucun avertissement** : le journal disait « chaîne Solana configurée » sans signaler que les appels
  échouaient. (c) Le journal d'un poste atteint 11 Mo sans rotation visible.
- **À faire.** Masquer les secrets, journaliser en avertissement un échec répété de la chaîne, borner la taille.

### Q11. CI à chaque commit et PR (analyse, format, tests, build) : **FAIT** (avec trous, voir Q2)
- **Preuve.** Un workflow `ci` dans chacun des 6 dépôts ; `v1` ajoute `release` (tests, binaires, paquets, installeur),
  `governance`, `workloads`, `tests`, CodeQL.

### Q12. Historique de CI consultable, succès et échecs : **FAIT**
- **Preuve.** Sur les 300 derniers runs de `v1` : 275 réussis, 24 échoués, 1 annulé. `v1-network` : 157 runs dont 113
  échoués (dont 14 sur pull request) ; `v1-chain` 118 (5 échecs) ; `v1-api` 64 (9) ; `v1-web` 105 (6) ; `v1-desktop`
  75 (0). L'historique remonte au 15/11 pour les dépôts composants (la scission en dépôts séparés).
- **À faire.** Mettre le lien de l'historique dans le dossier de livrables ; exporter les chiffres en fin de période.

### Q13. Merges bloqués en cas d'échec sur la branche principale : **ABSENT** (règle écrite, non appliquée)
- **Constat.**
  - `v1` : une seule règle (« merging queue ») qui **ne cible aucune branche** (`include` vide) ; `main` et `dev` ne sont
    pas protégées.
  - Les 5 composants sont privés : GitHub refuse la protection de branche sans offre payante (message « Upgrade to GitHub
    Pro or make this repository public »).
  - Rien n'empêche donc de fusionner une PR dont la CI est rouge, ni de pousser directement. Le job `required` de la
    release existe mais n'est exigé nulle part.
- **À faire.** Dans `v1`, cibler `main` et `dev` avec : PR obligatoire, contrôle `required` exigé, 1 approbation. Pour les
  composants : rendre les dépôts publics (O1) ou souscrire l'offre.

### Q14. Au moins un cas documenté où la CI a arrêté un changement cassé : **FAIT** (à rédiger)
- **Preuve.** `v1-network`, branche `codex/task-propagation` : **6 runs bloqués** par la règle de taille (1 et 2/12),
  puis 1 par la politique de dépendances ; `fix/reseau-protocole` bloquée par la règle de taille puis la politique de
  dépendances (2/12) ; `chore/deny-drop-rustsec-2026-0587` (7/12).
- **À faire.** En faire une fiche : le changement, l'étape qui l'a arrêté, la correction, la date. Le point faible :
  sans protection de branche (Q13), la preuve que le blocage était *obligatoire* manque.

### Q15. Outils d'analyse configurés dans la CI : **PARTIEL**
| Composant | Outils en CI | Manque |
|---|---|---|
| `v1-network` | `rustfmt`, `clippy -D warnings` (`unsafe` interdit, `unwrap`/`expect` en avertissement), règle de taille, `cargo-deny` (avis de sécurité, licences, sources) | couverture, fuzzing |
| `v1-api` | `gofmt`, `go vet`, `go test -race` | analyse statique plus poussée, `govulncheck` |
| `v1-web` | `vue-tsc`, tests, build | **linter** (aucun script `lint`), audit npm |
| `v1-chain` | `cargo check` | format, clippy, tests |
| `v1-desktop` | lecture de `package.json` | tout |
| `v1` | CodeQL (1 alerte ouverte : permissions de workflow), contrôles de cohérence des versions épinglées | scan de secrets |

### Q16. Mesure initiale et mesure finale : **ABSENT**
- **Constat.** Aucun rapport d'analyse statique stocké. L'état actuel est propre (clippy passe avec `-D warnings`), mais
  le point de départ n'a pas été enregistré.
- **À faire.** Reconstituer le point de départ en lançant les mêmes outils sur le commit du 1er septembre (environ une
  heure de calcul pour `v1-network`), puis la mesure finale ; écrire les deux rapports et ce qui a été corrigé entre les deux.

### Q17. Règles adoptées, règles désactivées avec raison : **PARTIEL**
- **Constat.** Les règles sont dans `Cargo.toml` (`unsafe_code = "forbid"`, `unwrap_used`, `expect_used`) et `deny.toml`
  (les trois avis ignorés portent une raison écrite, bonne pratique). Mais sur 34 `#[allow(...)]`, **seuls 4 ont une
  raison** ; 30 n'en ont pas.
- **À faire.** Justifier les 30 (bon candidat d'issue pour débutant) et lister les règles dans le rapport.

### Q18. Journal de dette technique : **ABSENT**
- **Constat.** Il n'existe que 2 `TODO` dans le code Rust ; la dette connue vit dans la tête de l'équipe et dans des
  messages.
- **Candidats à consigner** (ce qu'on sait, pourquoi on ne l'a pas fait, coût approximatif) :
  - la migration de `bincode` 1.3.3 (non maintenu) pour le format de données de la chaîne ;
  - le relais « Unsupported » non résolu sur certains réseaux ;
  - le numéro de version identique entre deux livraisons : la mise à jour automatique refuse une version égale (issue
    `v1#14`), si bien que les installations déjà faites ne reçoivent pas les correctifs du jour ;
  - le règlement par plusieurs relais (qui paie les frais) ;
  - la CI trop faible de `v1-chain` et `v1-desktop` ;
  - de nombreuses branches locales anciennes et environ 94 entrées modifiées ou non suivies dans la copie de travail de
    `v1` (branche `wip/dev-prod-split`) ;
  - un seul nœud public (le VPS) : pas de redondance du point d'entrée.

### Q19 à Q22. Revue de code : **ABSENT**
- **Constat.**
  - `CONTRIBUTING.md` : « An integrator merges their own pull requests after CI, without a second review. » C'est
    l'opposé de l'exigence (« pas de merge sans revue d'un autre membre »).
  - Le contrôle d'approbation (`.claude/approvals.yml`) est un contrôle **automatique**, pas un autre membre.
  - Revues relevées depuis le 1er septembre : l'ancien dépôt `Network` (actif jusqu'au 4/11) 11 PR dont 3 avec
    une revue (5 revues : 2 de `ThomasW03`, 3 de robots) ; `v1` 22 PR dont 1 avec une revue (un robot) ; `v1-network` (15 PR),
    `v1-chain`, `v1-api`, `v1-web` et `v1-desktop` : **0 revue**. Sur toute son existence, `Network` comptait 40 revues sur
    38 PR, en grande partie avant septembre.
  - Cible du guide : **5 PR revues** par des collègues, réparties dans l'équipe, **1 cas** où la revue a changé le code.
  - Cette session de travail a elle-même fusionné plusieurs PR (`v1#32` à `v1#35`, `v1-network#14` et `#15`, etc.) sans
    seconde revue humaine : à ne pas reproduire d'ici la soutenance.
- **À faire.** Modifier `CONTRIBUTING.md` (fin de l'auto-fusion), activer l'approbation obligatoire (Q13), et que les trois
  membres (`ThomasW03`, `Luis1454`, `Mogza`) se relisent mutuellement avec de vrais commentaires. Garder une trace
  du cas où une revue a conduit à une modification.

---------------------------------------------------------------------------------------------------

## 4. Livrables à remettre avant la soutenance : état

| Livrable du guide | État | Où le produire |
|---|---|---|
| Note de périmètre et justification | à créer | `docs/eip-tech5/scope.md` |
| Licence, analyse, compatibilité des dépendances | à créer (Rust déjà vérifié) | `LICENSE`, `license-analysis.md` |
| Landing, installation, contribution | à compléter | `README.md`, `CONTRIBUTING.md`, `docs/user/` |
| Rapport de reproductibilité daté | à créer (réel) | `reproducibility-report.md` |
| Liste des issues ouvertes | à créer | issues GitHub + lien |
| Journal daté des appels à contributions | à créer (réel) | `outreach-log.md` |
| Contributions reçues et échanges | à créer (réel) | `contributions.md` |
| Refus ou changements demandés, motivés | à créer (réel) | `contributions.md` |
| Note de gouvernance et plan après l'EIP | à créer | `GOVERNANCE.md`, `post-eip-plan.md` |
| Chiffres de trafic | à relever | `traffic.csv` |
| Note de politique de test | à créer | `testing-policy.md` |
| Rapport de couverture (part du chemin critique) | à créer | CI + `coverage.md` |
| Liste des régressions attrapées | matière existante, à rédiger | `regressions.md` |
| Validation des entrées et gestion d'erreurs | à rédiger | `failure-cases.md` |
| Scénarios de résilience et résultats | matière existante, à rédiger | `resilience.md` |
| Lien vers l'historique de CI | FAIT | page Actions de chaque dépôt |
| Cas où la CI a bloqué un changement cassé | matière existante, à rédiger | `ci-blocked-change.md` |
| Rapports d'analyse statique, initial et final | à créer | `static-analysis-initial.md`, `-final.md` |
| Historique des PR et commentaires de revue | à produire | PR GitHub |
| Journal de dette technique | à créer | `technical-debt.md` |

(Tous les fichiers `docs/eip-tech5/…` sont à créer dans ce dossier.)

---------------------------------------------------------------------------------------------------

## 5. Ce qu'il faut créer, ajouter, modifier

### 5.1 À CRÉER
1. Les 14 documents `docs/eip-tech5/*` du tableau ci-dessus.
2. `LICENSE` dans chaque dépôt ouvert, plus l'inventaire des licences tierces.
3. `GOVERNANCE.md`, `ROADMAP.md`, `CODE_OF_CONDUCT.md`, `CREDITS.md`.
4. `.github/ISSUE_TEMPLATE/` (bug, amélioration, tâche débutant) et les labels ; au moins 5 issues bien rédigées.
5. Jobs de CI : couverture, scan de secrets (`gitleaks`), licences Go et npm, tests de `v1-chain` et `v1-desktop`, linter du
   site, `govulncheck`.
6. Règles de protection de branche pour `main` et `dev`.
7. Tests de fuzzing sur le décodage des messages réseau.
8. Le labo de résilience versé dans le dépôt.

### 5.2 À AJOUTER à l'existant
1. README : capture, non-objectifs, prérequis, variables d'environnement, lancement des tests.
2. `CONTRIBUTING.md` : ce qui est accepté ou non, contribution d'un inconnu, conventions de code, délai de réponse.
3. Une raison sur chacun des 30 `#[allow(...)]`.
4. Un avertissement de journal quand la chaîne échoue de façon répétée.
5. Des tests de chemin critique manquants, repérés par la couverture.

### 5.3 À MODIFIER
1. **`SECURITY.md`** : c'est le texte modèle de GitHub, intact (versions « 5.1.x / 4.0.x » et « Use this section to… »).
   Le fichier est **public**. À réécrire : versions réellement suivies, canal de signalement, délais.
2. **`CONTRIBUTING.md`** : supprimer l'auto-fusion sans revue ; aligner sur « revue par un autre membre ».
3. **Règle GitHub de `v1`** : elle ne cible aucune branche ; la faire viser `main` et `dev`.
4. **Visibilité** des dépôts composants (décision de l'équipe, O1).
5. **Journal du nœud** : ne plus écrire la clé du service Solana.
6. **Numérotation des versions** : une nouvelle livraison doit changer de numéro (issue `v1#14`).
7. **Champs `license`** (Cargo, Go, npm) alignés sur le fichier `LICENSE`.
8. **`ci.yml` de `v1`** (alerte CodeQL sur les permissions).
9. **Langue** : le README dit « documentation en anglais » ; les issues, les noms d'étapes de CI du réseau et des
   ADR récents sont en français. Choisir et appliquer.

---------------------------------------------------------------------------------------------------

## 6. Plan d'action et calendrier (au 17 décembre)

Le guide place presque tout avant fin novembre. Ce qui est en retard ne se « rattrape » que par du travail réel, daté du
jour où il est fait. Il ne faut pas antidater : mieux vaut un historique court et vrai qu'un historique long et faux.

### Décisions à prendre par l'équipe, cette semaine (elles bloquent le reste)
1. **Périmètre** : tout ouvrir, ou ouvrir un composant (O1).
2. **Licence** et **titulaire des droits** (O2). À confirmer auprès de l'école si besoin.
3. **Rendre les dépôts composants publics** : indispensable pour les contributions externes, le test de
   reproductibilité et la protection de branche, **après** le scan de secrets de tout l'historique (O7).
4. **Qui relit qui** (Q19 à Q22) et fin de l'auto-fusion.

### Ordre de travail proposé
| Étape | Contenu | Effort |
|---|---|---|
| 1. Hygiène (1 jour) | Réécrire `SECURITY.md` ; révoquer la clé exposée et masquer la clé dans le journal ; scanner tout l'historique avec `gitleaks` ; cibler la règle GitHub sur `main` et `dev` ; corriger `CONTRIBUTING.md` | petit |
| 2. Décisions et licence (1 jour) | `scope.md`, `LICENSE`, `license-analysis.md`, alignement des champs | petit |
| 3. Qualité, rédaction (2 à 3 jours) | `testing-policy.md`, `regressions.md` (à partir des runs), `ci-blocked-change.md`, `failure-cases.md`, `resilience.md`, dette technique | moyen |
| 4. Qualité, outillage (2 à 3 jours) | tests de `v1-chain` et `v1-desktop` en CI, couverture, linter du site, `govulncheck`, mesure de départ et mesure finale | moyen |
| 5. Revues croisées (en continu) | chaque PR relue par un autre membre, avec commentaires ; garder le cas où la revue a changé le code | continu |
| 6. Ouverture (dès que les dépôts sont publics) | labels, modèles d'issue, 5 issues (3 pour débutants), README avec capture, `CONTRIBUTING.md` complété | moyen |
| 7. Contributeurs (dès que possible, puis en janvier si la soutenance le permet) | liste de 8 à 10 lieux, 5 appels adaptés, journal daté, relance, traitement des retours, remerciements | long, dépend de l'extérieur |
| 8. Reproductibilité | une personne extérieure, une machine propre, rapport daté | court, après 6 |
| 9. Gouvernance et après-EIP | `GOVERNANCE.md`, `ROADMAP.md`, `post-eip-plan.md` | petit, avant fin décembre |

**Réalisme.** Les étapes 1 à 5 et 9 sont faisables avant la fin du mois : ce sont les plus certaines. Les étapes 6 à 8
dépendent de gens extérieurs. Deux contributions externes en deux semaines ne sont pas garanties : à annoncer en
soutenance avec ce qui a été tenté.

---------------------------------------------------------------------------------------------------

## 7. Risques

- **Publier sans scanner** : rendre un dépôt public expose tout son historique, branches et anciens commits compris.
- **Licence incohérente** : « MIT » dans un `Cargo.toml` sans fichier, et aucune licence sur le dépôt public.
- **Règles non appliquées** : les règles écrites (« personne ne pousse directement », « revue obligatoire ») ne sont
  vérifiées par rien ; un évaluateur qui regarde les réglages le verra.
- **Travail non commité** : environ 94 entrées modifiées ou non suivies et de nombreuses branches locales sur le poste ; une perte de disque
  perdrait du travail. À consigner, puis commiter ou nettoyer.
- **Dépendance à un seul point d'entrée** : un seul nœud public (le VPS), dont l'identité a changé le 14/12. L'application
  vient d'être corrigée (17/12), mais les installations déjà faites ne reçoivent pas la mise à jour (numéro de version
  identique).
- **Dépôts anciens** : `Workbench` a 137 issues ouvertes et une licence MIT : un visiteur le prend pour le projet
  actuel. À archiver ou à renvoyer clairement vers `v1`.

---------------------------------------------------------------------------------------------------

## 8. Limites de cet audit

- Lu uniquement dans les dépôts GitHub et sur le poste. Je n'ai pas vu : le tableau « Project 12 », les échanges avec le
  mentor ni les comptes rendus de séances, les salons de discussion, ni le dépôt privé `planning-private` (32 issues
  internes). Une partie des livrables du guide existe peut-être ailleurs.
- Couverture de test **non mesurée** : les chiffres de tests sont des comptes statiques de fonctions de test, pas des
  exécutions ni des taux de couverture.
- Le scan de secrets est par motifs. Un outil dédié peut trouver davantage.
- Les chiffres de revues et de runs de CI viennent de l'API GitHub à la date de l'audit ; les 300 derniers runs de `v1`
  ne couvrent que depuis le 9 décembre.
- Les propositions (chemin critique, cibles de couverture, choix de licence) sont des suggestions à valider par l'équipe,
  pas des constats.
