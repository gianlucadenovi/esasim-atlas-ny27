# Atlas NY27 · Paper: learn

The trainings of the paper: the dance learned from nothing, with the same pinned simulator on every machine.

Installs its own MuJoCo 3.17.0, MuJoCo Warp 4.0.0 and Warp 1.16.0 (CUDA 12, so that older cards work too) in a folder of the worker's cache, and leaves the worker's own packages as they are.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-paper-learn` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Atlas, movements and library | Files | Several connections. |
| `start` Policy to go on from | Files | Optional. |
| `after` After | Anything | Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `policy` Policy | Files (pt) |  |
| `curve` Learning curve | Files (json) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `task` What it learns | select | `"Copy the movements"` |  |
| `minutes` Minutes of learning | number | `240` |  |
| `robots` Robots learning at once | number | `0` |  |
| `seed` Seed | number | `1` |  |
| `card` Graphics card | number | `0` |  |
| `settings` Settings | textarea | `""` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
