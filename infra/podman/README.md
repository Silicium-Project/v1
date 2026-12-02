# Installation Podman et laboratoire NAT dev

Image locale conservée : `localhost/silicium-node:dev-1.1.27` (~156 Mo), utilisateur par défaut 10001. Elle contient le binaire qualifié et les certificats publics, aucune identité, donnée, configuration VPS ou clé. Les identités sont créées dans le volume `/data` au démarrage. Les modèles et moteurs optionnels ne sont pas embarqués ; le node signale les workloads indisponibles et peut télécharger les modèles manquants. Ce laboratoire qualifie le réseau, pas l'ensemble des workloads ni les règlements blockchain.

Depuis la racine du dépôt, construire avec les artefacts Linux du pipeline release dev 46357165787 :

```sh
mkdir -p outputs/podman-build
cp infra/podman/Containerfile outputs/podman-build/
cp outputs/qualification/release-linux-final/silicium-node outputs/podman-build/
sha256sum outputs/podman-build/silicium-node
# attendu : a55a7c3d6ea58f11a2a03d0f79603b14b22e67908869054acf87bcc8ba869c5a
podman build -t localhost/silicium-node:dev-1.1.27 outputs/podman-build
podman build -t localhost/silicium-nat-lab:1 -f infra/podman/Containerfile.router infra/podman
```

Pour une installation simple, monter un répertoire persistant accessible à l'UID 10001 avec son `node.toml` : `podman run --userns=keep-id:uid=10001,gid=10001 -v "$PWD/node-data:/data:Z" localhost/silicium-node:dev-1.1.27`. Les paramètres dev et l'identité du bootstrap sont ceux du client desktop (`apps/desktop/src-tauri/src/node_config.rs`). Ne jamais partager un volume entre nodes.

## Laboratoire IPv4

Prérequis : Podman rootless avec netavark, VPN dev actif, absence de conflit avec 172.29.0.0/24 et 10.210.0.0/16. Le collecteur est atteint par un tunnel SSH authentifié via le VPN, écoute seulement sur l'adresse VPN du laptop :

```sh
ssh -N -o ExitOnForwardFailure=yes -L 10.77.0.3:18089:127.0.0.1:8081 luis@10.77.0.1
# Dans un autre terminal :
python3 infra/podman/nat-lab.py 8
```

Le script crée un relais WAN 172.29.0.2 connecté au bootstrap dev, puis huit LAN internes et huit routeurs nftables indépendants, NATés en 172.29.0.11 à .18. Aucun port node n'est publié. Le trafic direct vers les LAN voisins est bloqué ; chaque espace node filtre les entrées qui contourneraient son routeur. Les nodes utilisent le relais WAN pour tester la traversée des NAT sans dépendre du hairpin de la box. Chaque node est limité à 192 Mio / 0,25 CPU. Le laboratoire tourne comme root **dans les espaces utilisateur rootless**, pour monter les volumes appartenant à l'utilisateur hôte. L'image d'installation conserve son utilisateur non privilégié.

Données et clés persistantes : `outputs/nat-lab/` (local uniquement). Le script échoue en cas de collision de noms et laisse les ressources pour diagnostic. Ne pas le relancer sur un laboratoire existant.

```sh
podman ps --filter label=silicium.lab=nat
podman logs sil-nat-node-1
podman exec sil-nat-router-1 nft list ruleset
podman kill --signal SIGINT sil-nat-node-1
podman start sil-nat-node-1
```

Pour arrêter/supprimer les seules ressources du laboratoire, conserver les données puis supprimer les conteneurs avant les réseaux portant le label `silicium.lab=nat`. L'image reste disponible. Le tunnel SSH doit rester actif pour la remontée au collecteur ; son arrêt laisse les rapports en attente sur disque.

## Gestion persistante

`nat-lab.py` reste le créateur initial non idempotent : ne pas le relancer sur le laboratoire existant. Le contrôleur idempotent s'appuie sur les mêmes noms, réseaux et répertoires `outputs/nat-lab/`. Il ne supprime aucun conteneur, réseau, volume, identité ou donnée.

Installer et activer le service utilisateur (rootless, sans `sudo`) depuis la racine du dépôt :

```sh
infra/podman/sil-nat-lab install
sil-nat-lab status
sil-nat-lab start
sil-nat-lab stop
sil-nat-lab scale 9
sil-nat-lab scale 8
```

Le nombre souhaité est enregistré dans `outputs/nat-lab/managed-state.json`, distinct du manifeste de création. Il est limité à 0–16 et vaut 8 si aucun état géré n'existe. Une montée ajoute des LAN internes `10.210.N.0/24`, un routeur NAT à l'adresse WAN `172.29.0.(N+10)` et un volume propre `node-N/`. Une baisse arrête les nœuds de plus grand indice avec SIGINT et conserve conteneurs, réseaux et volumes pour les reprendre plus tard. `scale 0` arrête tout le laboratoire, sans effacer ses données.

`silicium-nat-lab.service` démarre au lancement du gestionnaire utilisateur, supervise la réconciliation et reprend les conteneurs après un redémarrage du service ou de la machine. À chaque démarrage, il vérifie les conteneurs via Podman, recrée les espaces réseau manquants, puis réapplique les routes et les règles nftables. Il n'utilise aucun PID enregistré. `status` vérifie les nœuds attendus, l'absence de nœuds excédentaires, les routes et les filtres NAT. L'arrêt envoie SIGINT aux nodes en parallèle avec un délai de 55 secondes, puis coupe les espaces/routeurs sans données applicatives. Les volumes restent intacts. Le gestionnaire reste isolé des processus conmon : son redémarrage ne les tue pas. Un ancien état Podman incohérent après une interruption est réconcilié et vérifié avant d'annoncer un arrêt réussi.

Le tunnel `silicium-nat-collector.service` est associé au laboratoire : démarré avec lui, arrêté avec lui et relancé en cas de coupure. Il utilise un compte SSH non privilégié et rejoint le VPS par son adresse VPN. Le profil VPN système reste géré séparément. Configurer `~/.config/silicium/nat-collector.env` (mode 600) avant l'installation :

```ini
SIL_LAB_SSH_KEY=/chemin/vers/cle_ssh
SIL_LAB_SSH_HOST_ALIAS=hote_deja_verifie_dans_known_hosts
SIL_LAB_SSH_DEST=operateur@10.77.0.1
SIL_LAB_COLLECTOR_BIND=10.77.0.3:18089
```

La clé reste dans son fichier protégé, jamais dans l'image ni le dépôt. Sans ce fichier, le tunnel est ignoré ; les nodes peuvent démarrer. Sans VPN/tunnel, les rapports s'accumulent jusqu'à la capacité de leur file, puis les pertes sont signalées : cette conservation n'est pas illimitée. `status` distingue l'état du laboratoire de celui du processus tunnel ; un état sain des conteneurs ne prouve pas une livraison de télémétrie.

## Résultat historique du laboratoire

Huit identités retrouvées dans le collecteur réel, rapports âgés de sept secondes, 5 à 10 pairs déclarés chacun ; Playwright sur le site VPN affiche douze nodes. Les huit adresses NAT distinctes ont été vérifiées dans les logs du relais. Le port TCP 4011 local est accessible, le port du LAN voisin expire. Les connexions via relais fonctionnent. Plusieurs événements DCUtR échouent avec `AttemptsExceeded(3)` : la réussite générale du hole punching reste à diagnostiquer. Les succès vers le desktop ne prouvent pas un succès entre les huit NAT.

Preuves locales : `outputs/qualification/nat-summary.json`, `nat-source-check.json`, `nat-isolation.json`, `nat-dcutr.json`, `nat-browser-result.json`, `nat-governance.png`. Ce laboratoire logiciel partage un hôte et une sortie Internet ; il ne qualifie ni IPv6, ni les NAT de plusieurs opérateurs physiques.

## Image du correctif DCUtR

Le correctif d'identité est proposé dans [v1-network #2](https://github.com/Silicium-Project/v1-network/pull/2). Pour construire une image locale avec le composant `network` actuellement sélectionné et conserver le support Solana :

```sh
python3 infra/podman/build-local-dev.py
# Sur un laboratoire neuf (noms libres) :
SIL_NODE_IMAGE=localhost/silicium-node:dev-dcutr2 SIL_NODE_VERSION=1.1.27-dcutr2 python3 infra/podman/nat-lab.py 8
```

Le constructeur exige Rust 1.99.1 et les dépendances Cargo en cache, utilise temporairement les sources locales du composant réseau, restaure le lock de la chaîne et ne met aucune clé dans l'image. Le binaire indique les commits réseau/distribution ; l'image porte le commit réseau en label OCI. C'est une compilation locale de validation, distincte de l'artefact optimisé de release. L'image de release 1.1.27 est conservée.

Sur ce laptop, l'ancien tunnel transitoire a été remplacé par cette unité utilisateur persistante. Le profil `sildev3` doit être actif avec l'adresse configurée. Aucun changement de configuration VPS n'est requis.

## Chaîne dev et incidents du laboratoire

Le laboratoire configure désormais la même chaîne que le client desktop dev (RPC Solana devnet, programme 5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx, relais HTTPS dev). Les LAN internes n'ont pas de DNS. Le contrôleur résout le RPC sur le laptop, rétablit les entrées RPC/site privé dans le fichier hosts partagé par l'espace et son node, puis les vérifie. Il rafraîchit l'adresse au plus une fois par minute et répare ce fichier régénéré par Podman après un redémarrage, sans recréer les identités ni les volumes. Le VPN doit joindre 10.77.0.1. Le défaut précédent, sans section chaîne, produisait des erreurs `transient_error` sur les validations d'escrow et de slot ; ce n'était pas un échec du hole punching.

Les alertes rouges RPC couvrent cinq minutes d'historique et peuvent subsister après un redémarrage corrigé. Les arrêts précédents non propres et les pertes d'observations sont conservés comme preuves de couverture ; ils ne sont pas effacés pour remettre le graphe au vert. Les nouveaux containers utilisent SIGINT pour un arrêt propre. Les rôles d'exécution ne sont pas activés par cette correction de configuration réseau.

L'extension de la configuration chaîne aux neuf processus du laboratoire a exposé des réponses HTTP 429 du RPC public et le plafond de 128 processus/threads du relais. Cette charge de chaîne n'est pas qualifiée avec l'endpoint public par défaut : mutualiser/borner les lectures et le backoff, ou fournir un endpoint dimensionné, avant une campagne de tâches. Augmenter seulement les limites de threads ne corrige pas la limitation RPC.

## Qualification du service

Huit tests unitaires/fonctionnels simulant Podman vérifient le changement de taille, la conservation de la configuration et de l'identité, les collisions, la reprise des espaces et l'attente de fin d'arrêt. Le service utilisateur a été installé et son unité vérifiée avec `systemd-analyze --user verify`. Tests réels : 8 → 9 → 8 nodes, LAN 9 interne distinct, puis arrêt/redémarrage complet. Les empreintes des neuf identités/configurations sont inchangées ; huit nodes et leur relais sont laissés actifs, le neuvième à l'arrêt avec ses données. Le dernier cycle complet a pris environ 50 s pour l'arrêt propre et 22 s pour le démarrage avec validation des routes/filtres. Traces locales : `outputs/qualification/lab-service-cycle.json`.

Pour reconstruire l'image attendue par défaut par le gestionnaire : `SIL_NODE_IMAGE=localhost/silicium-node:dev-flow4 python3 infra/podman/build-local-dev.py`, puis construire le routeur avec le Containerfile correspondant. L'image reste sans identités ni configuration du laptop ; chaque node monte son propre répertoire de données. Le service local utilise le checkout d'installation : conserver ce répertoire ou réinstaller le service depuis le nouveau checkout lors d'un déplacement.

Les commandes de réveil ciblent explicitement le seul processus principal du gestionnaire (`--kill-whom=main`) ; les processus de nodes et conmon ne reçoivent pas les signaux de réconciliation. Un test empêche le retour d'une diffusion du signal à tout le service.

Les erreurs RPC répétées observées pendant le diagnostic provenaient d'entrées hosts manquantes : la résolution échouait dans les LAN sans DNS. Après réparation, un appel getSlot depuis le node répond HTTP 200 ; une fenêtre complète non tronquée de cinq minutes contient 1095 appels RPC réussis et aucun échec. La commande status signale `rpc-resolution:N` si les entrées nécessaires manquent. La limite de processus initiale du relais reste à 128 après la réparation.

## Limitation RPC avec seize nodes

La réparation DNS seule ne suffit pas à seize workers derrière la même sortie Internet : le fournisseur RPC répond HTTP 429. Le node espace désormais le contrôle de disponibilité de chaîne à dix secondes (au lieu de deux) et le sépare des annonces de présence. Un RPC lent ne bloque donc plus ces annonces. Les claims conservent leur lecture fraîche, sans réutilisation d'un ancien slot. Les échecs successifs déclenchent un délai de 2, 4, 8, 16, 32 puis 60 secondes ; une réussite réinitialise ce délai. Ce mécanisme borne les nouvelles tentatives, sans garantir la capacité d'un endpoint public pour une campagne de tâches arbitraire.

La suite sil-node compte 119 tests réussis, avec régressions sur le recul progressif, sa réinitialisation, la lecture fraîche des claims et la fréquence RPC de deux vrais pairs inactifs. L'image locale `dev-flow4` contient ce correctif ; identités et configurations sont conservées lors du remplacement des containers.
