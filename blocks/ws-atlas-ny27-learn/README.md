# Atlas NY27 · Learn

The Atlas on wheels learns with SuperMimic in MuJoCo: to stand, roll, walk and cross obstacles; to skate on fast tracks with curves; or to copy captured movements while it balances.

Wire a Project assets block with lib/*.py, the robot's .xml, the objects' .prop.json and (for the movements) motions/*.json to Files. Start from: a policy .pt of this block, to go on training it (the dance starts from the skating). Settings: JSON on top of the defaults (lr, horizon, batch, wm_width, noise ...).

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-learn` · version 2 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Files | Files | lib/*.py, the robot, the objects, the movements Several connections. |
| `start` Start from | Files | A policy of this block, to go on training it Several connections. Optional. |
| `after` After | Anything | Only an order: this block starts when what is wired here is done Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `policy` Policy | Files (pt) | The best and the last policy, and what it needs to go on training |
| `curve` Learning curve | Files (json) | How it learned |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `task` What it learns | select | `"Stand, roll, walk and obstacles"` |  |
| `minutes` Minutes of learning | number | `60` |  |
| `robots` Robots learning at once | number | `0` | 0: 2,048 on a GPU |
| `seed` Seed | number | `1` |  |
| `backend` Backend | select | `"NVIDIA"` |  |
| `settings` Settings of SuperMimic | textarea | `""` | JSON on top of the defaults |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
