# Graphe, flux observés et trajectoires de tâches

La page `/gouvernance` utilise les connexions déclarées pour placer les nodes par attraction/répulsion. Les positions restent identiques tant que la topologie ne change pas. Les distances ne représentent ni une position géographique, ni un RTT. Les grands réseaux sont regroupés ; les flux internes sont comptés et les liens entre groupes projetés.

Le collecteur conserve les rapports signés et transmet leurs nouvelles arrivées sur `/v1/governance/stream`. Le curseur initial précède la lecture de la fenêtre pour permettre la reprise sans trou, avec déduplication côté navigateur. Les lectures sont bornées et indexées ; une lacune de rétention entraîne un rechargement explicite. Une table de compteur conserve des curseurs monotones sans changer les huit colonnes du journal existant, ce qui permet de revenir à l'ancien binaire API.

## Lecture du trafic

Les animations et les tracés affichés à la sélection représentent des événements instrumentés, pas une capture de paquets IP. Les compteurs sur 60 secondes utilisent les tailles et horodatages déclarés. Une taille manquante reste inconnue ; un zéro mesuré reste un zéro. Les échecs de transfert sont distingués. Le débit affiché est partiel : il ne couvre pas tous les octets de l'interface ni tous les protocoles.

La cadence effective dépend de la publication des rapports par les nodes, puis d'une lecture incrémentale du collecteur au plus une fois par seconde. L'interface indique les interruptions et tente une reprise ; un ancien collecteur sans SSE conserve une actualisation périodique.

## Reconstituer une tâche

Saisir l'identifiant exact et choisir « Reconstruire la trajectoire ». La recherche charge les rapports retenus sur 30 jours sans remplacer la vue réseau courante. Les filtres fragment/tentative distinguent les branches, y compris les tentatives échouées. Choisir une étape met le graphe en pause à sa date de réception/observation ; l'export conserve les événements et les références de preuve signée.

`actor` désigne l'auteur de l'action et `observer` le node qui la rapporte. `gossip_received.detail.peer` désigne le pair qui a réellement transmis l'enveloppe au node récepteur ; `origin_peer` reste le publieur gossip. L'auteur métier ne remplace jamais le pair intermédiaire. Les références `parent`, `claim_event`, `submit_event` et `verifier_events` sont conservées. Les horloges de machines différentes ne sont pas interprétées comme une preuve d'ordre causal ou de latence.

Les anciens rapports ne contiennent pas le pair intermédiaire perdu par l'ancienne instrumentation. Aucun chemin rétrospectif n'est inventé. Pertes, fenêtre tronquée et références absentes sont affichées. Le graphe borne le nombre de flux tracés, tandis que chronologie et export conservent les autres observations chargées.

## Qualification effectuée

- Web : 353 tests unitaires, vérification TypeScript, build et 12 tests Playwright sur un vrai collecteur local avec SQLite et rapports signés ; succès, échec, filtrage, export, relecture, clavier et accessibilité.
- API : suite Go complète avec détecteur de courses et go vet ; reprise, rétention, limites de curseur, refus d'accès et stream HTTP/2 maintenu après une période inactive.
- Réseau : 55 tests sil-net et 119 tests sil-node ; quatre tests initialement ignorés, dont les deux tests collecteur explicitement lancés et réussis.
- Parcours réel local : trois nodes libp2p, chaîne simulée FakeChain sans paiement Solana ; une tâche avec publication, claim, calcul, submit, vérification et finalisation. Une qualification supplémentaire vérifie les téléchargements attribués à leur tâche, fragment et tentative. Le navigateur reconstitue 64 étapes et 21 sauts, sans référence manquante pour cet échantillon.
- Laboratoire : huit nodes et leur relais mis à jour avec l'image propre `localhost/silicium-node:dev-flow2`, conservant les volumes et NAT distincts. Cela ne met pas à jour automatiquement les autres installations.

Les traces et captures sont dans le checkout de qualification `v1-governance-followup/outputs/qualification/flow-*`. Les fixtures synthétiques sont limitées à localhost ; elles ne sont pas injectées dans le collecteur dev.

## Livraison dev

Les composants sont proposés dans `v1-web#2`, `v1-api#1` et `v1-network#3` (cette dernière PR dépend de la branche DCUtR de `v1-network#2`).

Le workflow `governance` peut être lancé avec l'entrée `deploy_dev=true` après publication des pointeurs de composants. Le déploiement dépend des qualifications fonctionnelle et multinode ; il cible uniquement API et web dans l'environnement development. Il conserve les installateurs sur le serveur sans les rapatrier, conserve les dépôts, sauvegarde API/web, puis vérifie HTTPS privé, l'accès VPN sans jeton et le flush SSE à travers Caddy. Une erreur déclenche la restauration. Les binaires des autres nodes se mettent à jour séparément.

## Fluidité de la vue directe

La vue directe demande et conserve les 200 derniers rapports ; l’inventaire conserve les autres nodes, y compris silencieux. Le plafonnement est signalé, sans supprimer les rapports du collecteur. Les sélections de période et les recherches de tâches gardent la fenêtre historique jusqu’à 2000 rapports, avec avertissement de troncature. Le stream reprend depuis le même curseur, indépendamment de la taille initiale.

Les rapports sont immuables côté interface (réactivité superficielle), les détails JSON ne sont générés qu’à l’ouverture et les trajectoires ne sont calculées qu’après sélection d’une tâche. Les événements déjà reçus ne sont pas retraités à chaque simple avancée de l’horloge directe.

Mesure locale Playwright sur le même échantillon réel de 360 rapports / 11 nodes : affichage 1125 → 360 ms, travail navigateur sur dix secondes 1,39 → 0,28 s, tas JS 33,9 → 9,7 Mo ; JSON initial 7,55 → 4,28 Mo. Mesure ponctuelle locale, sans prétendre représenter la latence VPN ; les captures et mesures sont conservées dans `outputs/qualification/governance-*-local.json` du checkout de qualification.

Contrôle du site dev après déploiement (workflow 46711577887) : stream connecté, réception incrémentale sans polling complet, 11 nodes, aucun jeton et aucune erreur JavaScript. Le VPN local étant sans adresse à ce moment-là, ce contrôle passe par un tunnel SSH vers l’adresse privée du VPS, avec TLS valide ; il ne qualifie pas la connectivité VPN actuelle du laptop. Sur ce parcours réel, le travail navigateur observé passe de 1,13 à 0,53 s et le tas JS de 45,6 à 11,6 Mo. Les temps d’ouverture de 1,3 et 1,5 s incluent des transferts/cache différents et ne constituent pas une mesure contrôlée du démarrage.

## Gestion du laboratoire

Le service utilisateur et les commandes `sil-nat-lab start|stop|status|scale N` sont dans [infra/podman](../infra/podman/README.md). Le nombre désiré (0–16) est durable ; les identités/données et NAT indépendants restent conservés lors d'une réduction. Huit tests simulés et les cycles réels 8 → 9 → 8 / arrêt-redémarrage valident la gestion. Les règles sont vérifiées par nft avant application et réparées après une interruption partielle. Le tunnel collecteur est désormais une unité persistante associée, configurée localement sans clé embarquée.

Après le redémarrage du laptop, le VPN `sildev3` est absent. Le tunnel attend son retour ; certaines files de télémétrie ont saturé et déclarent des pertes. Les traces ne sont pas effacées et l'état sain des conteneurs ne doit pas être interprété comme une collecte complète. La réactivation du VPN requiert les droits administrateur locaux ; aucun accès root au VPS n'est requis.

### Reprise après remise du VPN

La connexion privée et le tunnel sont rétablis. Le contrôle direct Playwright confirme HTTPS sur 10.77.0.1, stream SSE, réception sans polling complet, absence de jeton supplémentaire et d'erreurs JavaScript. Le laboratoire, passé à 16 nodes pendant l'intervention, conserve ce nombre. Le relevé final vérifie les 16 identités via leurs API locales : rapports âgés de 0,5 à 11,4 s, relais à 0,9 s. Les files ont repris leur vidange ; les pertes de l'interruption restent déclarées.

Les signaux des commandes de réveil/redimensionnement étaient diffusés aux enfants du service. Ils ciblent désormais explicitement le seul processus principal du gestionnaire (`--kill-whom=main`). Un test de non-régression couvre les commandes start/scale ; le test réel conserve les PID des 16 nodes, du relais et de leurs moniteurs conmon lors d'un réveil. Traces : `outputs/qualification/vpn-resume/` dans le checkout de qualification.

## Lisibilité du réseau et correction des erreurs RPC

La vue générale n'affiche plus le maillage ni les flèches permanentes : seuls huit échanges ponctuels au maximum sont animés, regroupés par liaison pour éviter les rafales superposées. La sélection d'un node montre jusqu'à douze liaisons contextuelles ; une tâche montre ses chemins regroupés par paire dirigée (32 maximum). Les identifiants denses apparaissent au survol, au clavier ou à la sélection. Les détails défilent dans un panneau borné et la chronologie distingue activité/incidents, réseau, appels blockchain et tous les événements. Les erreurs restent visibles dans la vue activité ; les événements bruts et exports sont conservés.

La cause mesurée des erreurs répétées était la résolution RPC absente dans les espaces LAN sans DNS : leurs fichiers hosts régénérés ne contenaient plus les noms nécessaires. Le gestionnaire répare ces entrées partagées au démarrage et lors des réconciliations, actualise la résolution via le laptop et vérifie leur présence dans status. La vérification getSlot depuis le réseau d'un node répond HTTP 200. Avant correction : 1278 erreurs observées dans l'échantillon initial. Après correction : fenêtre complète non tronquée de 242 rapports sur cinq minutes, 1095 RPC réussis, aucun RPC ni tâche échoué dans ce relevé. Les erreurs historiques restent conservées ; les couleurs n'ont pas été artificiellement modifiées.

Qualification locale : 353 tests web, build/TypeScript, 12 Playwright, huit tests du gestionnaire et aperçu avec les 19 reporters réels retenus. Le laboratoire reste au nombre demandé par l'opérateur (six workers pendant ce relevé). Traces : `outputs/qualification/governance-readable-*`, `readable-real-*`, `rpc-recovery-*` du checkout de qualification.

Le test de provenance réseau lisait aussi les fichiers temporaires `event-*.tmp` pendant leur renommage atomique, ce qui provoquait une course dans la qualification CI. Le lecteur de test ne prend maintenant que les événements `.json` terminés, avec un cas de non-régression. Les assertions métier restent inchangées ; les deux tests avec collecteur réel passent localement. Le code de production du node et l'image installée ne sont pas modifiés par cette correction du test.

Les animations d'arrivée utilisent les identités résolues dans l'ensemble de la fenêtre, même si l'émetteur n'apparaît pas dans le seul lot SSE entrant. Seuls les événements du lot nouvellement reçu sont animés ; les doublons ne le sont pas. Un test unitaire couvre ce cas et Playwright vérifie explicitement l'apparition de points animés.

Le test d'animation attend la reprise du stream après la purge initiale de la fixture, puis publie une communication nouvelle séparée. Les rapports rechargés en historique ne déclenchent pas d'animation ; l'arrivée suivante est explicitement vérifiée. Le test passe également avec une base fraîche, dans les douze parcours Playwright.

### Nouvelle limite révélée à seize nodes

Après le relevé sain à six workers, la montée à seize workers a reproduit des incidents : HTTP 429 du RPC public partagé par l'IP du laptop. Le correctif réseau `4af4407` réduit les lectures de disponibilité de 2 à 10 secondes, les sépare de la présence et ajoute un délai progressif après échec jusqu'à 60 secondes. Les lectures de claims restent fraîches. Les 119 tests du node passent. Le relevé antérieur de 1095 réussites décrit uniquement sa fenêtre à six workers ; il ne constitue pas une qualification à seize workers.

Le démarrage du relais léger vérifie aussi la présence du runtime ONNX avant tout téléchargement de modèle. Sans runtime dans l’image, il continue immédiatement sans embedding au lieu de télécharger un modèle inutilisable avant de publier sa première télémétrie (`dc91596`).
