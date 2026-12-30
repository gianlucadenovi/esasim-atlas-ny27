# Atlas NY27 · Look at a film

A small copy of a finished film and one picture every five seconds, to check it from afar; or full-size pictures at the seconds you name.

Folder: where the worker keeps the run's results. Film: the file's name.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-look-at-a-film` · version 3 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Outputs

| Port | Type | Description |
|---|---|---|
| `files` Preview and pictures | Files (mp4, jpg) |  |

## Settings

| Key | Type | Default | Description |
|---|---|---|---|
| `folder` Folder | text | `"C:\\EsaSim\\worker1\\data\\jobs"` |  |
| `film` Film | text | `"Atlas NY27 wide HD.mp4"` |  |
| `seconds` Only full-size pictures at these seconds | text | `""` |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
