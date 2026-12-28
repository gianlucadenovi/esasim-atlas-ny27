# Atlas NY27 · Perform

Atlas performs in MuJoCo with the trained policy: the whole New Year show, or any list of moves. 64 attempts; the best of those that stay up is kept.

Wire the same files as for the dance training to Files and its policy to Policy. Wire the result to Atlas NY27 · Stage (the show), Atlas NY27 · Film, or Atlas NY27 · Moves (a list of moves). A list looks like hiphop3:24, ride:16, skate:16 (name:beats, 100 beats a minute).

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-perform` · version 3 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Files | Files | lib/*.py, the robot, the movements Several connections. |
| `policy` Policy | Files | The trained dance policy (.pt) Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `results` The performance | Files (gz) | The robot's movement, 50 times a second |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `what` What | select | `"The simulated performance"` | The rehearsal moves Atlas along the choreography without simulating it: only to try the set and the cameras |
| `before` Dance before the button (72 beats) | text | `""` | Empty: hiphop3:24, ride:16, skate:16, hiphop5:16 |
| `after` Dance after midnight (64 beats) | text | `""` | Empty: excited:8, samba:16, spin:8, dancing@6:16, northern@2:8, greeting:8 |
| `plan` Only these moves (no show) | text | `""` | A list of moves to test on its own; empty: the whole show |
| `seed` Seed | number | `2027` |  |
| `backend` Backend | select | `"NVIDIA"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
