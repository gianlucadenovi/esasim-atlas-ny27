# Music: go on from a take

Continues a piece of music: what is there stays, and the empty window is composed so that it is the same song, by ACE-Step 1.5 SFT on every NVIDIA card of the worker.

Wire the pieces of music and a jobs.json: prompt, bpm, key, steps, guidance, and jobs with name, src, start and end of the window in seconds, lyrics and seeds. Run the block Text to music once on the worker first: it brings the model.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-music-go-on-from-a-take` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Music and jobs.json | Files | Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `music` The music | Files (m4a) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
