# Dev exclusivement via WireGuard

L'accès web utilise uniquement le VPN : aucun jeton ni formulaire de connexion supplémentaire. Le DNS public et Caddy restent inchangés. Pour les clients configurés, `dev.siliciumlabs.org` pointe vers `10.77.0.1`. Les autres domaines gardent leurs DNS habituels.

## Serveur existant sans sudo VPS

```sh
bash infra/vpn/install-user-dns.sh
```

À lancer dans le compte SSH ordinaire du serveur VPN. L'installateur extrait dnsmasq depuis un paquet APT vérifié, sans installer de paquet système, puis active un service systemd utilisateur. Le maintien de ce service après déconnexion SSH est assuré par `loginctl enable-linger` pour ce compte ; l'installation échoue si cette opération n'est pas autorisée.

Le résolveur écoute uniquement sur `10.77.0.1:8443`. Ce port TCP était déjà autorisé pour l'ancien site dev ; son accessibilité est une condition propre au VPS actuel, à vérifier sur un autre serveur. Il ne faut pas réutiliser ce port si un autre service l'occupe. Les clients utilisent DNS sur TCP dans le tunnel WireGuard ; ni règle de pare-feu, ni configuration Caddy n'est modifiée. Le résolveur refuse les autres zones et ne transfère aucune requête Internet.

```sh
dig +tcp @10.77.0.1 -p 8443 dev.siliciumlabs.org A
systemctl --user status silicium-vpn-dns-user.service
```

## Configuration à distribuer aux clients existants

Distribuer le bundle correspondant à leur système et architecture, en plus de leur profil WireGuard habituel. Aucun changement de clé ou nouvel enregistrement du pair n'est nécessaire. Le relais DNS local transporte UDP/TCP vers le résolveur TCP du VPN. Il écoute uniquement sur une adresse de boucle locale. Il n'y a pas d'authentification web supplémentaire ; les droits administrateur **locaux** servent uniquement à installer la configuration réseau.

### Linux avec wg-quick et systemd-resolved

Connecter le VPN, puis, depuis le bundle :

```sh
sudo bash linux/install-client.sh /etc/wireguard/sildev3.conf ./dns-relay
```

Le script vérifie le serveur et le relais avant de modifier le DNS. Il sauvegarde le profil avec ses permissions privées puis ajoute des hooks `resolvectl` dans la section Interface. Les clés, adresses, pairs et routes restent identiques. Les hooks rétablissent le DNS lors des prochaines connexions. Les profils ayant déjà une option DNS sont refusés pour éviter d'écraser une autre configuration.

**Ne pas utiliser `nmcli device modify/reapply` sur une interface wg-quick détectée comme externe.** Le profil déduit par NetworkManager peut être incomplet : un test réel a désactivé l'interface. Cette méthode a été retirée. Les profils gérés nativement par NetworkManager ne sont pas pris en charge par cet installateur wg-quick.

Retrait : même commande avec `remove` à la place du binaire. Les sauvegardes du profil restent sur le poste, protégées en root.

### macOS

Connecter le VPN, installer le LaunchAgent utilisateur, puis le résolveur du seul domaine dev :

```sh
bash macos/install-relay.sh ./dns-relay
sudo bash macos/configure-client.sh apply
```

Retrait : `sudo bash macos/configure-client.sh remove`, puis `bash macos/install-relay.sh remove`. La configuration `/etc/resolver/dev.siliciumlabs.org` requiert le VPN ; les autres domaines ne sont pas affectés.

### Windows

Voir `windows/README.md` pour l'installation administrateur locale et le retrait. Le bundle inclut un exécutable sans dépendance d'exécution. Une règle NRPT dirige uniquement le domaine dev vers le relais local ; les DNS des adaptateurs et les clés WireGuard restent inchangés.

## Vérification après installation

```sh
curl -fsS https://dev.siliciumlabs.org/health
```

Vérifier également la page `/gouvernance` sans jeton, les fichiers statiques et les appels API. Un navigateur forçant un autre DNS doit respecter la politique DNS du système pour le domaine VPN.

Le service VPS est déployé, et sa réponse TCP a été vérifiée depuis le laptop via WireGuard. Sur le laptop Fedora, l’installation locale a réussi : les 13 pages publiques ont été testées avec Playwright sur l’URL normale, sans exception TLS ni forçage DNS. Le graphe affiche 11 nodes et son API accepte le VPN sans jeton. Voir `VALIDATION.md` pour les preuves et limites. Les tests de dnsmasq réel et de génération de hooks passent localement. Les installateurs macOS et Windows ne sont pas encore validés sur leurs systèmes réels ; une compilation croisée ne constitue pas un test de leur intégration DNS.

## Alternative avec administration du serveur

`install-dns.sh` installe un DNS privé standard sur UDP/TCP 53, avec des droits root VPS. Les profils générés par défaut par `manage-peer.sh` avec `DNS = 10.77.0.1` correspondent à cette alternative. Ils ne conviennent pas au serveur utilisateur sur 8443 : pour ce mode, générer avec `DEV_DNS_MODE=user` (par exemple `sudo env DEV_DNS_MODE=user bash infra/vpn/manage-peer.sh add <nom> <clé-publique>`) et distribuer les bundles ci-dessus. WireGuard ne pousse pas automatiquement des réglages DNS à ses pairs.

## Tests et construction

```sh
python3 -m unittest discover -s infra/vpn -p 'test_*.py' -v
(cd infra/vpn/windows && go test -race ./...)
bash infra/vpn/build-client-bundles.sh /chemin/de/sortie
```

Les bundles contiennent les scripts, le binaire du relais et des sommes SHA-256. Aucun profil privé ni clé ne doit être ajouté aux archives.
