# Atlas NY27 · Test

Puts a trained Atlas policy through its exam in MuJoCo: skills, courses, traps, bad conditions and moving ground, or every dance move and the whole show. Nothing is learned.

Wire the same files as for the training to Files and a policy of Atlas NY27 · Learn to Policy. The exam follows from what the policy learned. Results go to the Atlas NY27 · Dashboard.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-test` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Files | Files | lib/*.py, the robot, the objects, the movements Several connections. |
| `policy` Policy | Files | The trained policy (.pt) Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `results` Results | Files (json) | Scores and recordings, for the dashboard |
| `summary` Scores only | Files (json) | The scores without the recordings |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `which` Policy tested | select | `"Best in training"` |  |
| `backend` Backend | select | `"NVIDIA"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
