# Dev exclusivement via WireGuard

Le DNS public reste inchangé. Caddy refuse les connexions provenant hors VPN. Le certificat public existant reste utilisé.

La vue DNS privée du VPN répond `10.77.0.1` pour `dev.siliciumlabs.org`, sans modifier les fichiers hosts des clients. Le service DNS écoute uniquement sur l'adresse WireGuard, en UDP/TCP 53 ; les autres domaines sont transférés au résolveur habituel du VPS via `/etc/resolv.conf`. Aucun résolveur public n'est ouvert sur l'IP publique.

## Installation sur un serveur existant

À exécuter par l'administrateur du serveur depuis le checkout contenant ce correctif :

```sh
sudo bash infra/vpn/install-dns.sh
```

Cette commande ne redémarre pas Caddy et ne modifie pas sa restriction VPN. Le nouvel installateur VPN appelle aussi ce provisionnement pour les futures installations.

Contrôles depuis le VPN :

```sh
dig @10.77.0.1 dev.siliciumlabs.org A
dig +tcp @10.77.0.1 dev.siliciumlabs.org A
curl https://dev.siliciumlabs.org/health
```

Les profils produits par `manage-peer.sh add` contiennent maintenant `DNS = 10.77.0.1`. Les profils déjà installés doivent être mis à jour/réimportés avec cette option. WireGuard ne pousse pas de changement DNS depuis le serveur ; cela fait partie du profil client. Sous Linux, utiliser l'intégration DNS de NetworkManager ou celle de wg-quick/resolvconf de la distribution. Reconnecter le VPN applique la résolution privée ; sa déconnexion retire son DNS de la configuration active.

Il ne faut pas changer l'enregistrement DNS public ni distribuer une entrée hosts par poste. Un navigateur configuré pour forcer son propre DNS doit respecter la résolution privée du domaine VPN.

## Validation effectuée

Cinq tests utilisent un véritable dnsmasq, sur un port local non privilégié et avec un résolveur amont de test, sans modifier le DNS du poste : résolution privée UDP/TCP, absence de fuite AAAA/sous-domaines vers le DNS public, transfert des autres domaines, bind privé par défaut et refus d'injection dans la configuration. Les scripts shell passent bash -n.

```sh
python3 -m unittest discover -s infra/vpn -p 'test_dns.py' -v
```

Le service n'a pas encore été installé sur le VPS : la session SSH disponible exige une authentification sudo interactive pour installer le service système. Les tests locaux ne constituent pas une validation du déploiement serveur.

## Profils Linux existants

Après l'installation du service serveur, appliquer la résolution au profil NetworkManager actif :

```sh
bash infra/vpn/configure-client.sh sildev3
```

Cette commande vérifie le résolveur privé avant tout changement, ne modifie pas hosts, ne change pas les clés WireGuard et restaure les anciens paramètres DNS en cas d'échec. Le domaine dev utilise le DNS du VPN ; les autres domaines conservent le DNS habituel du poste. Les profils wg-quick et ceux d'autres systèmes doivent être réimportés avec le champ DNS inclus par le générateur.
