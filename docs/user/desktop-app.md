# Desktop application

The desktop application runs **your node**: it computes the tasks the network gives you, shows what you
did and what you earned. To submit a computation, the page **Run a computation** opens the website.

It is available for Windows and Linux. Check the SHA-256 sum published next to the installer. On
Windows, SmartScreen may warn you: the signing certificate is the project's own.

## 1. Prepare the computer

The first start asks for one of these, so that your earnings have an owner. You can do both.

### Link the computer to your account

1. On the website, open **Machines**, generate a link code, and choose to link this computer. The
   code is valid for 10 minutes and works once.
2. Your browser asks to open the desktop application. Accept. The application shows the account the
   code belongs to and the key of this computer.
3. Check the account, then confirm.

If the application does not open, type the code in the application.

**Never accept a code you did not generate yourself**: it would link your computer to someone else's
account. Only the public key and a signature leave your computer.

### Give your wallet

Two ways, in the first steps or in the page **Payments**:

- **Connect Phantom** opens a page of the website in your browser. Your wallet gives its public address there, and
  the application asks you to confirm it. The wallet signs nothing and pays nothing.
- **Type the address**: the public address of your Solana wallet, for example the one Phantom shows.

An address gives no access to your money. **Never enter a recovery phrase**: the application does not ask for one.

## 2. Make it work, and stop it

The switch at the top of the menu starts and stops this computer. A background service (the daemon)
starts the node and keeps it running.

**Closing the window does not stop the node**, unless you turn off *Go on when the window is
closed* in the settings. The service starts again with your session while the computer is turned on.
*Stop everything* in the settings stops the node and the service.

Stopping during a task loses that task: the application asks first.

## 3. The pages

| Page | What it shows |
|---|---|
| Home | the way of a task through the network, with what is on it now; your latest contributions; a summary |
| Tasks | every task this computer did, with its result and its payment; filters |
| Payments | where your earnings go, the balance, the earnings of each task, the transfers |
| Reputation | the verifications the chain has recognised, any proven fault, and the reliability of this computer |
| Run a computation | the kinds of computation, opened on the website |
| Task types | what this computer accepts to do |
| Log | the activity in plain words, and the technical log to send with a request for help |
| Account | the linked account, the wallet, the public key of this computer |
| Settings | window, service, updates, language, removal |

A kind of task you refuse is neither downloaded nor loaded in memory.

**Network reputation** is not a score: the chain counts the right verifications and records any proven fault. A proven
fault takes the part in reserve for that task, and this computer starts again as a new one. **Reliability** is a percentage, computed from the
recent tasks of this computer; it starts at 50% and decides how many tasks it takes at once. Both are read from the
running node: turn on your PC to see them.

The technical log starts at the last start of the node. A *warning* is an incident the node handled by itself; an
*error* is an action that failed. The page says when a known warning has no effect.

## 4. Your earnings

The network pays the key of this computer, on the Solana blockchain: this key signs the work, so the chain can only
pay it. **Silicium uses the test network of Solana: this SOL has no value in real money.**

Once you have given a wallet, the node **sends the earnings to it on its own**, every 10 minutes while it runs, as
soon as 0.0001 SOL are available. A wallet that has never been used waits for a first, larger transfer: Solana asks
for a minimum to open an account. Turn this off in the page **Payments** to make the transfers yourself. A change of
address applies to the next transfer.

- **Earned**: settled on the chain since the first task.
- **In reserve**: a part the chain keeps for a while: half at first, 37% after 10 payments, 26% after 20, and 5%
  from 60 on. It is due after 10 days for a computation, and after 24 hours or 20 verifications for a verification.
  This computer collects it on its own while it is running, once 0.00005 SOL are due. It is taken if a result proves
  wrong.
- **Available**: what can go to your wallet now. The computer keeps the minimum Solana asks of an account and
  0.00002 SOL for the next fees. Check the address: a transfer cannot be undone.

If a transfer gets no answer, look at its state in the list before you try again.

## 5. Updates

The application looks for a new version, downloads it, and checks its signature, size and SHA-256. It then
**asks you** before it installs anything: now, or after the current task. A version without a valid
signature from the release key is ignored.

## 6. Uninstall

Uninstalling removes the application, the node, its service, its key, its history and the link to your
account. A new installation starts without an account.

**Send your earnings to your wallet first.** If the key of this computer still holds some, the Windows
uninstaller asks what to do; on Linux the key file is kept and its path is shown.

- Windows: **Settings > Remove everything from this PC**, or the list of applications of Windows.
- Debian, Ubuntu, Fedora: remove the package `silicium` as usual.
- AppImage: use **Settings > Remove everything from this PC**, then delete the file.

Without internet, the computer stays in the list on the **Machines** page of the website: remove it there.

## 7. Two environments

The development build (`Silicium-Dev`) and the production build can be installed on the same
computer: they use separate data folders, ports, start-up entries and networks. The development site
is reachable through the project VPN only.

## Troubleshooting

| Problem | What to do |
|---|---|
| The node does not start | open the page **Log**, then *Technical log* |
| The node does not answer yet | wait; the page retries by itself |
| Link code unknown, expired or already used | generate a new code on the website |
| The application cannot update itself on Linux | only the AppImage and the distribution packages can update |

## If you lose or sell the computer

Revoke the machine on the **Machines** page. Before you hand the computer over, send your earnings to your
wallet, then uninstall the application.
