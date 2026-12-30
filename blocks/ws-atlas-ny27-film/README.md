# Atlas NY27 · Film

Films the recorded show frame by frame in 4K: every frame is the mean of dozens of pictures, with motion blur, depth of field and soft shadows. Then cuts the film, wide or tall.

Needs Chrome or Edge on the worker (every Windows PC has Edge) and its graphics card. The frames are kept in the worker's cache in pieces of ten seconds, each read back to be sure it is whole: a run that stops goes on where it was, and a browser that freezes is replaced by a new one. Only these seconds: a list such as 5, 30.5, 126 gives just those pictures, for a quick look; c218 gives the cover's camera at second 218. Wire the wide film into After on the tall one to draw them one after the other.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-film` · version 8 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Set, robot and recording | Files | cinema/*, warehouse/set-* and the robot of the project's assets Several connections. |
| `after` After | Anything | Starts when this is done; not read Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `film` The film | Files (mp4) |  |
| `pictures` Pictures | Files (jpg) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `size` Picture | select | `"4K wide (3840 x 2160)"` |  |
| `pictures` Pictures in each frame | number | `32` | More: smoother motion blur, softer shadows, less noise; the time grows with it |
| `only` Only these seconds | text | `""` | Such as 5, 30.5, 126: only these pictures. Empty: the film |
| `from_s` From (s) | number | `0` |  |
| `to_s` To (s), 0: the end | number | `0` |  |
| `every` One frame every | number | `1` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
