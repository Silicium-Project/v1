#!/usr/bin/env python3
"""Rootless Podman lab: each node behind an independent stateful NAT, no published ports."""
import json, pathlib, subprocess, sys, re, time, os, socket
P = pathlib.Path(__file__).resolve().parents[2]
STATE = P / 'outputs/nat-lab'
IMAGE = os.environ.get('SIL_NODE_IMAGE', 'localhost/silicium-node:dev-1.1.27')
VERSION = os.environ.get('SIL_NODE_VERSION', '1.1.27')
# Fixed dev endpoints from the desktop configuration. Resolve RPC on the host: internal LANs
# intentionally have no DNS service. The per-lab mapping is refreshed on each new lab creation.
RPC_IPV4 = socket.getaddrinfo('api.devnet.solana.com', 443, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
CHAIN_TEXT = '\n[chain]\nrpc_url = "https://api.devnet.solana.com"\nprogram_id = "5nvVoget71j65HtMZmfVJjnwSePDtrG5hzAPpjMbrMkx"\nrelay_url = "https://dev.siliciumlabs.org"\n'

COUNT = int(sys.argv[1]) if len(sys.argv)>1 else 8
if not 2 <= COUNT <= 16: raise SystemExit('count must be 2..16')
def run(*args):
    return subprocess.check_output(['podman', *map(str,args)], text=True).strip()
STATE.mkdir(parents=True, exist_ok=True, mode=0o700)
run('network','create','--subnet','172.29.0.0/24','--label','silicium.lab=nat','sil-nat-wan')
relay_data=STATE/'relay'
relay_data.mkdir(mode=0o700)
(relay_data/'node.toml').write_text('data_dir = "/data"\n[network]\nnetwork_id = "dev"\nlisten = ["/ip4/0.0.0.0/tcp/4011", "/ip4/0.0.0.0/udp/4011/quic-v1"]\nexternal_addresses = ["/ip4/172.29.0.2/tcp/4011", "/ip4/172.29.0.2/udp/4011/quic-v1"]\nrelay_server = true\nenable_mdns = false\nupnp = false\nbootstrap = ["/ip4/213.32.68.67/tcp/4002/p2p/12D3KooWC7oVKdj3QS8ckTfA8f62MR8TyadDLMSXGnUHFMRowLn4"]\n' + CHAIN_TEXT)
run('run','-d','--name','sil-nat-relay','--label','silicium.lab=nat','--user=0','--stop-signal=SIGINT','--network','sil-nat-wan:ip=172.29.0.2','--add-host','dev.siliciumlabs.org:10.77.0.1','--add-host',f'api.devnet.solana.com:{RPC_IPV4}','--memory=192m','--cpus=0.25','--pids-limit=128','-v',f'{relay_data}:/data:Z','-e',f'SIL_APP_VERSION={VERSION}','-e','SIL_OBSERVABILITY_URL=http://10.77.0.3:18089',IMAGE)
for attempt in range(240):
    logs=subprocess.check_output(['podman','logs','sil-nat-relay'],stderr=subprocess.STDOUT,text=True)
    match=re.search(r'12D3KooW[1-9A-HJ-NP-Za-km-z]+',logs)
    if match:
        relay_peer=match.group()
        break
    time.sleep(.5)
else:
    raise SystemExit('relay not ready: inspect podman logs sil-nat-relay')
(STATE/'wan-relay-peer.txt').write_text(relay_peer)
for i in range(1,COUNT+1):
    lan=f'10.210.{i}'
    run('network','create','--internal','--subnet',lan+'.0/24','--label','silicium.lab=nat',f'sil-nat-lan-{i}')
    router=f'sil-nat-router-{i}'
    run('run','-d','--name',router,'--label','silicium.lab=nat','--cap-add=NET_ADMIN','--sysctl','net.ipv4.ip_forward=1','--network',f'sil-nat-wan:ip=172.29.0.{i+10}','--network',f'sil-nat-lan-{i}:ip={lan}.254','localhost/silicium-nat-lab:1')
    rules=f'''table ip nat {{ chain postrouting {{ type nat hook postrouting priority srcnat; ip saddr {lan}.0/24 ip daddr != {lan}.0/24 masquerade; }}
}}
table inet filter {{ chain forward {{ type filter hook forward priority filter; policy drop; ct state established,related accept; ip daddr 10.210.0.0/16 drop; ip saddr {lan}.0/24 accept; }}
}}
'''
    subprocess.run(['podman','exec','-i',router,'nft','-f','-'],input=rules,text=True,check=True)
    ns=f'sil-nat-space-{i}'
    run('run','-d','--name',ns,'--label','silicium.lab=nat','--network',f'sil-nat-lan-{i}:ip={lan}.2','--add-host','dev.siliciumlabs.org:10.77.0.1','--add-host',f'api.devnet.solana.com:{RPC_IPV4}','localhost/silicium-nat-lab:1')
    run('run','--rm','--cap-add=NET_ADMIN','--network',f'container:{ns}','localhost/silicium-nat-lab:1','ip','route','replace','default','via',lan+'.254')
    input_rules=f'table inet lab_input {{ chain input {{ type filter hook input priority filter; policy drop; iifname "lo" accept; ct state established,related accept; ip saddr {lan}.254 accept; }}\n}}\n'
    subprocess.run(['podman','run','--rm','-i','--cap-add=NET_ADMIN','--network',f'container:{ns}','localhost/silicium-nat-lab:1','nft','-f','-'],input=input_rules,text=True,check=True)
    data=STATE/f'node-{i}'
    data.mkdir(mode=0o700)
    config=f'''data_dir = "/data"
[network]
network_id = "dev"
listen = ["/ip4/0.0.0.0/tcp/4011", "/ip4/0.0.0.0/udp/4011/quic-v1"]
enable_mdns = false
upnp = false
bootstrap = ["/ip4/172.29.0.2/udp/4011/quic-v1/p2p/{relay_peer}", "/ip4/172.29.0.2/tcp/4011/p2p/{relay_peer}"]
[control]
bind = "127.0.0.1"
port = 8760
[log]
level = "info"
'''
    (data/'node.toml').write_text(config + CHAIN_TEXT)
    run('run','-d','--name',f'sil-nat-node-{i}','--label','silicium.lab=nat','--user=0','--stop-signal=SIGINT','--network',f'container:{ns}','--memory=192m','--cpus=0.25','--pids-limit=128','--security-opt=no-new-privileges','-v',f'{data}:/data:Z','-e',f'SIL_APP_VERSION={VERSION}','-e','SIL_OBSERVABILITY_URL=http://10.77.0.3:18089',IMAGE,'--config','/data/node.toml','--roles','worker,verifier')
    print(f'node {i}: {lan}.2 -> stateful NAT 172.29.0.{i+10}',flush=True)
(STATE/'manifest.json').write_text(json.dumps({'count':COUNT,'image':run('image','inspect',IMAGE,'--format','{{.Id}}'),'limitation':'Shared laptop upstream NAT; distinct container NATs. No hole-punch success implied.'},indent=2))
