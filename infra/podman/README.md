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

## Résultat observé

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

Le tunnel de ce laptop est maintenant géré par `silicium-nat-collector.service`, unité systemd utilisateur transitoire avec redémarrage automatique. État : `systemctl --user status silicium-nat-collector`. Arrêt : `systemctl --user stop silicium-nat-collector`. Après redémarrage de la machine, recréer le tunnel avant de relancer les nodes. Aucun changement de configuration VPS n'est requis.

## Chaîne dev et incidents du laboratoire

Le laboratoire configure désormais la même chaîne que le client desktop dev (RPC Solana devnet, programme 5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx, relais HTTPS dev). Les LAN internes n'ayant pas de DNS, le script résout l'IPv4 du RPC sur le laptop et ajoute les noms nécessaires à l'espace réseau au démarrage ; recréer le laboratoire si l'adresse RPC change. Le VPN doit joindre 10.77.0.1. Le défaut précédent, sans section chaîne, produisait des erreurs `transient_error` sur les validations d'escrow et de slot ; ce n'était pas un échec du hole punching.

Les alertes rouges RPC couvrent cinq minutes d'historique et peuvent subsister après un redémarrage corrigé. Les arrêts précédents non propres et les pertes d'observations sont conservés comme preuves de couverture ; ils ne sont pas effacés pour remettre le graphe au vert. Les nouveaux containers utilisent SIGINT pour un arrêt propre. Les rôles d'exécution ne sont pas activés par cette correction de configuration réseau.

L'extension de la configuration chaîne aux neuf processus du laboratoire a exposé des réponses HTTP 429 du RPC public et le plafond de 128 processus/threads du relais. Cette charge de chaîne n'est pas qualifiée avec l'endpoint public par défaut : mutualiser/borner les lectures et le backoff, ou fournir un endpoint dimensionné, avant une campagne de tâches. Augmenter seulement les limites de threads ne corrige pas la limitation RPC.
