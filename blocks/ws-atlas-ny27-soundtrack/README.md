# Atlas NY27 · Soundtrack

Mixes the composed takes on the show's clock and adds the sounds of the story: the blast, the button, the countdown, the fireworks.

Wire music/*.py to Files and the composed takes (MP3) to Takes. Which take plays when is the PLAN at the top of music/sound_show.py.

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-soundtrack` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker |

## Inputs

| Port | Type | Description |
|---|---|---|
| `files` Files | Files | music/*.py Several connections. |
| `takes` Takes | Files | The composed takes, MP3 Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `music` The soundtrack | Files (mp3) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
