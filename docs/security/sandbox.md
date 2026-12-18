# Isolation of external programs (`sil-sandbox`, `sil-render-wasm`)

Users submit data, not code. The risk is a bug in the program that parses the data.

## Always

Empty environment plus an explicit allow list (no node token or variable is inherited), imposed
working directory, deadline that kills the program and its children, bounded output, and confined
relative paths without symbolic links.

## WebAssembly engines (all platforms, recommended)

A `.wasm` engine runs in wasmtime with no filesystem, no network, bounded memory and a deadline. The
isolation is the same on every system.

## Native engines on Linux

The launcher `sil-sandbox-launch` applies, then executes the program:

| Protection | Mechanism |
|---|---|
| no IPv4, IPv6, netlink or packet sockets | seccomp |
| writes only in the working directory, reads only in listed paths | Landlock |
| memory, file size and CPU time bounded | resource limits |

If Landlock or seccomp is missing, the launch fails; there is no partial isolation. Linux 5.13 or
later is required. UNIX sockets stay possible.

## Native engines on Windows

The process tree is terminated at the end (Job Object). `strict` mode refuses to launch a native
engine; use a WebAssembly engine.
