# Essai réel : deux machines derrière leurs box, avec puis sans le VPS

Environnement **dev** uniquement. Durée : environ 45 minutes.

## Ce qu'il faut

| Rôle | Machine | Réseau |
|---|---|---|
| **A** | un PC avec Silicium Dev | box 1 |
| **B** | un PC avec Silicium Dev | box 2, ou partage de connexion 4G |
| **R** (étape 3) | une 3e machine avec Silicium Dev | joignable d'internet : box 3 avec le port **4011 TCP et UDP** redirigé vers elle |

Sans R, les étapes 1 et 2 restent valables. L'étape 3 ne l'est pas : deux machines derrière leurs box ne peuvent pas se trouver sans un troisième nœud joignable.

## 1. Installer la nouvelle version (A, B, R)

Le numéro de version n'a pas changé (1.1.27) : rien ne vous proposera la mise à jour.

1. Dans Silicium Dev, désactivez le PC, puis quittez l'application.
2. Téléchargez et lancez https://dev.siliciumlabs.org/downloads/Silicium-Dev_1.1.27_x64-setup.exe
3. Ouvrez Silicium Dev et activez le PC.
4. Copiez `voir-reseau.ps1` sur la machine et lancez, depuis son dossier :

```powershell
powershell -ExecutionPolicy Bypass -File .\voir-reseau.ps1
```

La première section doit dire `OK : fbb62a3`. Sinon, arrêtez-vous là.

## 2. VPS allumé

Attendez **7 minutes**, application ouverte : les pairs publics ne sont enregistrés que toutes les 5 minutes. Lancez ensuite le script sur chaque machine.

| À regarder | Attendu |
|---|---|
| Sur A, B figure dans les pairs (et inversement) | oui |
| Adresses de B vues par A | contiennent `p2p-circuit` si B est derrière sa box |
| Journal | `perforation de NAT` : avec un résultat `Ok`, le lien est devenu direct |
| Sur R | `joignable` ou `UPnP : port ouvert`, puis `serveur de relais status=Enable` |
| Pairs publics retenus sur A et B | une adresse de R, en plus de celle du VPS |

Une machine dont la box accepte UPnP peut se retrouver joignable sans redirection. C'est le cas vu sur ce PC le 14/12, par intermittence. Elle n'est alors plus « derrière une box » : notez-le, ou coupez UPnP sur cette box pour l'essai.

## 3. VPS coupé

Arrêtez le nœud dev du VPS (la prod n'est pas touchée) :

```powershell
ssh -t vps-ovh "sudo systemctl stop silicium-node-dev"
```

Puis, sur A et B : désactivez le PC, réactivez-le, attendez 3 minutes et lancez le script.

| Résultat sur A | Signification |
|---|---|
| R et B dans les pairs, aucun `VPS dev` | **réussi** : le réseau tient sans le VPS |
| B a une adresse `p2p-circuit` contenant la fin de l'identifiant de R | B est joint en passant par R |
| R seul | la mémoire des pairs marche, pas le relais : notez les adresses de B vues à l'étape 2 |
| aucun pair | R n'était pas retenu ou n'est pas joignable : vérifiez la redirection de port |

**Redémarrez le nœud du VPS à la fin**, sinon le site dev reste sans réseau :

```powershell
ssh -t vps-ovh "sudo systemctl start silicium-node-dev"
```

## À me renvoyer

La sortie du script de chaque machine, aux étapes 2 et 3, avec l'heure de la coupure. Elle contient les adresses IP publiques des machines : ne la publiez pas ailleurs.
