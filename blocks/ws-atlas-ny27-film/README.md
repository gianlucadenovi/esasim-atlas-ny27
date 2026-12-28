# Atlas NY27 · Film

Films the recorded performance with Blender's path tracer: real materials, light and motion blur; adds titles and music. Finished frames are kept, so a run that stops goes on where it was.

Wire film/*.py and the robot's .robot.json to Files, the show recorded by Atlas NY27 · Perform to The performance, and the soundtrack to Music. The first run gets Blender (about 400 MB) into the worker's cache. Try a few seconds first (From, To, One frame every), then the whole film.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-film` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Files | Files | film/*.py and the robot's .robot.json Several connections. |
| `show` The performance | Files | show.json.gz Several connections. |
| `music` Music | Files | The soundtrack, from the first second of the film Several connections. Optional. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `film` The film | Files (mp4) |  |
| `pictures` Pictures | Files (jpg) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `quality` Quality | select | `"Good (1920 x 1080)"` |  |
| `from_s` From (s) | number | `0` |  |
| `to_s` To (s), 0: the end | number | `0` |  |
| `every` One frame every | number | `1` | 1: the film; more: only pictures, for a quick look |
| `samples` Samples, 0: from the quality | number | `0` |  |
| `backend` Backend | select | `"NVIDIA"` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
