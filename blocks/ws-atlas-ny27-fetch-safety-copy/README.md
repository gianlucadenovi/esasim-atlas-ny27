# Atlas NY27 · Fetch safety copy

Takes the policy a training keeps on this machine every ten minutes, while the training goes on.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-fetch-safety-copy` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Outputs

| Port | Type | Description |
|---|---|---|
| `policy` Policy | Files (pt) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `tag` Which training | select | `"basics"` |  |
| `whole` Also what it needs to go on training | bool | `false` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
