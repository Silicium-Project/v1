# Qualification du 1 décembre 2026

## Mesuré sur le VPS et le laptop Fedora

- Résolveur dnsmasq 2.92 en service systemd utilisateur sur `10.77.0.1:8443`, sans sudo VPS ; linger activé pour ce compte.
- DNS public autoritatif inchangé : `213.32.68.67`.
- Après installation locale, résolution système du domaine dev : `10.77.0.1`. DNS du lien VPN : `127.0.0.55:1054`, domaine routé `~dev.siliciumlabs.org`.
- Les requêtes d'un domaine extérieur continuent de passer par le DNS Wi-Fi. Le résolveur privé refuse les autres zones.
- URL normale `https://dev.siliciumlabs.org/` : HTTP 200, pair `10.77.0.1`, certificat validé sans exception. Tunnel toujours actif avec `10.77.0.3/32`.
- Playwright Chromium, sans proxy, forçage DNS, certificat personnalisé ni exception TLS : 13 pages publiques en HTTP 200, aucune erreur JavaScript ni réponse same-origin >=400 observée : `/`, `/produit`, `/blockchain`, `/installation`, `/a-propos`, `/reseau`, `/faq`, `/types-de-calcul`, `/workers`, `/contact`, `/confidentialite`, `/mentions-legales`, `/gouvernance`.
- Gouvernance : graphe de 11 nodes, API HTTP 200 avec `access=dev_vpn`, aucune entrée de jeton ni en-tête Authorization envoyé par le test.
- Contrôle depuis le VPS vers son adresse publique, hors du chemin VPN : connexion interrompue par Caddy, comme attendu. La restriction VPN est conservée.

## Régressions rencontrées et traitement

- Réappliquer le DNS via NetworkManager sur l'interface externe créée par wg-quick a désactivé celle-ci. Cette méthode a été supprimée ; l'utilisateur a remonté le tunnel d'origine. Le chemin livré configure uniquement resolved et les hooks wg-quick, sans réapplication NetworkManager.
- Le premier contrôle du relais pouvait précéder son écoute effective : arrêt avant modification du profil. L'attente de disponibilité a été ajoutée, puis l'installation locale et les tests web ont réussi.

## Limites

Les installateurs macOS et Windows n'ont pas été exécutés sur leurs systèmes réels. La compilation des binaires et les tests du relais sous Linux ne qualifient pas NRPT, LaunchAgent ou le résolveur macOS. Le redémarrage complet du laptop et la reconnexion réelle après ajout des hooks ne sont pas encore testés. Les pages applicatives nécessitant un compte existant ne font pas partie du parcours sans session ci-dessus.

Les traces Playwright et captures sont conservées localement dans `v1-governance-followup/outputs/qualification/native-vpn-*`. Elles ne contiennent pas de profil WireGuard ni de clé privée.
