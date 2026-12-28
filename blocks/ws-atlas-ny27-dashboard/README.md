# Atlas NY27 · Dashboard

Atlas on wheels in 3D while it learns or is tested, with what its head measures and how well it is doing.

Wire a Telemetry block (channels race, clip, course, dance) to Live, and the learning curve or the results of a test to Results. The dots are the ground as the head's depth camera and lidar measure it: green where it can roll, yellow when it sees a step.

An [EsaSim](https://esacode.com/) blueprint block: a view that draws in the browser, in JavaScript (`frontend.js`, `function render(ctx)`).

| | |
|---|---|
| Block | `ws-atlas-ny27-dashboard` · version 5 |
| Workspace | Gianluca De Novi's workspace |
| Author | Gianluca De Novi |

## Inputs

| Port | Type | Description |
|---|---|---|
| `live` Live | Stream | The figures and recordings sent while it learns Optional. |
| `results` Results | Files | The learning curve, or the results of a test Several connections. Optional. |

## Use it in EsaSim

In a workspace, open **Projects > Blocks > New block**, choose this kind of block, copy the ports and settings above and paste the code; or ask an AI assistant connected to EsaSim (MCP) to create it from this folder.
