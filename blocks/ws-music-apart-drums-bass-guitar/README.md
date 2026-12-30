# Music apart: drums, bass, guitar

Separates finished music into drums, bass, guitar, piano, voice and the rest with Demucs, to arrange a soundtrack anew from several takes.

Wire one or more pieces of music. For each it gives six mp3 files, named piece__drums.mp3, piece__bass.mp3, piece__guitar.mp3 and so on. The first run downloads Demucs into a Python of its own in the worker's cache (about 3 GB).

An [EsaSim](https://esacode.com/) blueprint block: it runs on a worker, in Python (`backend.py`, `def run(ctx)`).

| | |
|---|---|
| Block | `ws-music-apart-drums-bass-guitar` · version 1 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |
| Runs on | Any worker, NVIDIA GPU |

## Inputs

| Port | Type | Description |
|---|---|---|
| `music` Music | Files | mp3, wav, flac or m4a Several connections. |

## Outputs

| Port | Type | Description |
|---|---|---|
| `stems` The parts | Files (mp3) |  |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
