# Desktop application

The desktop application runs **your node**: it computes the tasks the network gives you and shows
what you did. To submit a computation, use the website.

It is available for Windows and Linux. Check the SHA-256 sum published next to the installer. On
Windows, SmartScreen may warn you: the signing certificate is the project's own.

## 1. Link the computer to your account

1. On the website, open **Machines**, generate a link code, and choose to link this computer. The
   code is valid for 10 minutes and works once.
2. Your browser asks to open the desktop application. Accept. The application shows the account the
   code belongs to and the key of this computer.
3. Check the account, then confirm.

If the application does not open, type the code in the application.

**Never accept a code you did not generate yourself**: it would link your computer to someone else's
account. Only the public key and a signature leave your computer.

## 2. Activate the computer

On the dashboard, activate this computer. A background service (the daemon) starts the node and keeps
it running.

**Closing the window does not stop an activated node.** To stop it, deactivate the computer in the
application. The daemon starts again with your session while the computer stays activated.

The node log is `node.log` in the application data folder; the application also shows its end.

## 3. Updates

The application checks a signed release manifest, downloads the installer, checks its size and
SHA-256, and installs it only when the node has no computation in progress. A manifest without a
valid signature from the release key is ignored.

## 4. Two environments

The development build (`Silicium-Dev`) and the production build can be installed on the same
computer: they use separate data folders, ports, start-up entries and networks. The development site
is reachable through the project VPN only.

## Troubleshooting

| Problem | What to do |
|---|---|
| The node does not start | read `node.log` |
| The node does not answer yet | wait; the page retries by itself |
| Link code unknown, expired or already used | generate a new code on the website |
| The application cannot update itself on Linux | only the AppImage and the distribution packages can update |

## If you lose or sell the computer

Revoke the machine on the **Machines** page and deactivate the node before you hand the computer
over.
