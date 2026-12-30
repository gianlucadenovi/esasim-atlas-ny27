<!-- esasim: cover -->
![Atlas NY27](assets/cover.jpg)
<!-- /esasim: cover -->

<div align="center">

<!-- Banner: the project's cover shows above; the same picture is pictures/banner.jpg. -->

# Atlas NY27

**A robot on two wheels learns to balance, skate and dance in simulation, then blows up a warehouse and dances into 2027 on a skyscraper's roof. Not an animation: every movement is a trained policy keeping its balance under real physics.**

![type](https://img.shields.io/badge/type-robot%20learning%20%26%20film-blue) ![language](https://img.shields.io/badge/language-Python%20%C2%B7%20JavaScript-3776AB) ![runs on](https://img.shields.io/badge/runs%20on-NVIDIA%20GPU%20%7C%20browser-6f42c1) ![method](https://img.shields.io/badge/method-SuperMimic-2e7d32) ![physics](https://img.shields.io/badge/physics-MuJoCo-orange) [![made with](https://img.shields.io/badge/made%20with-EsaSim-0b7285)](https://esacode.com/)

**[Watch the film on YouTube](https://www.youtube.com/watch?v=nLaxmxm6ztw)**

**A tribute to the tremendous work done at Boston Dynamics.** Independent project, not made or endorsed by them.

</div>

## Overview

A night in a warehouse. Atlas rolls in, presses *play* on the music console and dances among the racks. Then it finds a big red button that nobody should push. It pushes it. The warehouse is gone, and the dance goes on on a helipad above the city, until midnight and the fireworks.

The show lasts four minutes and twelve seconds, in **one take of one simulation, without a cut**. Nobody placed the robot's joints by hand. The dance moves come from people (motion capture), but a person has feet and Atlas has wheels: how to stay up, lean into a curve, push off, spin and land is what the policy had to find by itself.

| | |
|---|---|
| ![The music console](pictures/press.jpg) | ![The wave in the blue room](pictures/blue.jpg) |
| *It starts its own music: the hand really reaches the button* | *The wave, in blue light* |
| ![Locking among the racks](pictures/jump.jpg) | ![House](pictures/kick.jpg) |
| *Locking, among the racks* | *House, leaning into a step* |
| ![The red button](pictures/button.jpg) | ![The blast](pictures/blast.jpg) |
| *Do not push* | *It pushed* |
| ![The rooftop](pictures/roof.jpg) | ![Skating through water](pictures/splash.jpg) |
| *The rooftop, above the city* | *Skating through a puddle, leaning into the curve* |
| ![Countdown](pictures/countdown.jpg) | ![Midnight](pictures/finale.jpg) |
| *Four to go* | *Midnight* |

What it shows:

- **Learning in imagination.** The robot learns a model of its own body, then practises inside that model. This is SuperMimic, on one gaming graphics card.
- **Dancing while balancing.** Moves made for feet, done on two wheels: house, locking, shuffle, hip hop, waves, and jumps with a full turn in the air.
- **One simulation, two ways to see it.** The same take plays in your browser, where you move the camera, and becomes a 4K film.

## Flows

Run them in this order. Each training starts from what the one before learned.

| Flow | What it does |
|---|---|
| **1 · TRAIN the basics** | Stand, roll, walk and cross an obstacle course, with a live view. |
| **2 · TEST the basics** | Skills, the course, an unseen course, traps, bad conditions and moving ground, level by level. No training. |
| **3 · TRAIN skating** | Straights, long arcs, slaloms and figures of eight, faster and faster, up to 5.3 m/s. |
| **4 · TRAIN the dance** | Follows captured dances and its own skating, with a live view. |
| **4 · TEST the dance** | Every move and the whole show, beside the dancer it copies; then shoved, with weak motors and with extra weight. No training. |
| **5 · THE SHOW** | The whole show in the browser, with sound. **Open this one first**: it needs no training and no run. |
| **6 · THE FILM** | Draws the show in 4K, wide (16:9) and for phones (9:16), with titles, sound and credits. |
| **Choose the moves** | See every captured movement on Atlas, put a dance together and test whether it can be danced. |

The flows named *Lab* are the workshop: mostly the soundtrack's many attempts.

## How to watch the show

1. Open **5 · THE SHOW** and switch to **View**.
2. Press *Start the show*, with the sound on.
3. The camera follows Atlas. Drag to look around it, scroll to come closer. A **3D mouse** (3Dconnexion) works too.

**You need** Chrome or Edge and a decent graphics card. To train or to draw the film you also need a worker with an NVIDIA GPU: the robot was trained and filmed on an RTX 3070 with 8 GB.

## How it learns

**SuperMimic** (Liao et al., [arXiv 2610.28480](https://arxiv.org/abs/2610.28480)) works in a loop:

1. **Practise.** 2,048 robots move at once in MuJoCo Warp, on the graphics card.
2. **Understand.** A neural network, the *world model*, learns from sequences of 8 steps to predict what the robot's body will do next.
3. **Imagine.** The policy tries 24 steps ahead inside that prediction. Because the prediction is a neural network, the policy learns directly which way each command should change, instead of guessing.

This is a **re-implementation**, not the authors' code, on a robot and a task that are not theirs.

**What the policy knows**, 50 times a second: how its body is tilted and moving, the angles and speeds of its joints, which wheels carry weight, its last commands, and where the dance should be 1, 6 and 15 steps ahead (up to 0.3 s). That is 199 numbers. **What it decides**: the commands of 20 motors, the two wheels included. The motors have limits: their torque falls with speed, they answer with a delay, and their strength differs from robot to robot, so the policy cannot count on perfect ones.

In the basics it also feels the ground through a map of 45 points around its feet, noisy and a little off, as a real sensor's would be. There it learns to roll where it can and to lift its legs where a step is too tall for its wheels, which have a 12 cm radius.

**From a person to a robot on wheels.** The captured movements (Mixamo) are fitted to Atlas's body: joints, hands and head follow the dancer, and the path of the feet becomes a path for the wheels. The show joins about fifty of them on a clock of 100 beats a minute, with skating in between, so that every move starts on the beat.

## Results

The policy of the show, on 256 test robots during its last training on an RTX 3070:

| | |
|---|---|
| Test dances completed without a fall | **99.6%** |
| Joints, average error against the dancer | 2.2° |
| Hands, average error | 2.2 cm |
| Place on the floor, average error | 7.5 cm |

Those tests are short dances. The whole show is much harder: more than 12,000 decisions in a row, with no second chance. In a last test, 64 robots started it: **50 of 64 danced all 252 seconds without a fall** (78%). Nine of the other fourteen fell at the same moment, in one house step on the rooftop. The film shows a take that made it, from the first second to the last.

The dance was trained for about four hours in all, after about an hour of skating, on that one card.

## The film

The film is drawn by the same scene as the live view, one frame at a time, with no hurry:

- **64 pictures blended into each frame**, for motion blur, soft edges, soft shadows and depth of field;
- 3840 × 2160 and 2160 × 3840, 30 frames a second, 7,810 frames for the show;
- a virtual director with its own shots for each format, so that Atlas is always in the picture;
- sounds placed from the simulation: the wheels follow their real speed, and each landing sounds when it happens.

The soundtrack is composed by an open music model (ACE-Step 1.5) at 100 beats a minute, then arranged to follow the show: the button, the silence before the blast, the countdown and midnight.

## What is simulated and what is drawn

**Simulated:** Atlas. Its body, motors, contacts and wheels, in MuJoCo, commanded by the trained policy. No joint is moved by hand.

**Drawn around it:** the warehouse, the blast, the city, the wet roof, the drones, the lights and the fireworks. They follow the story and do not touch the robot. The buttons light up on time, they do not feel the hand.

**In the browser** the show plays that one take, recorded from the simulation. To run the physics yourself, press **Run** in flow 5: a worker with an NVIDIA GPU simulates the whole show again, with many robots at once. The *Preview* in *Choose the moves* has no physics, and says so.

## Limits

- Simulation only: nothing here was tried on a real robot.
- The robot is a look-alike made for the EsaSim marketplace. Its masses and motors are estimates, not Boston Dynamics' data.
- In the dance the policy does not see the room. It follows a path planned to stay clear of the racks.
- The policy commands the body, legs, arms and wheels. Neck and wrists follow the dance with their own controllers, and the fingers are held still.

## What lives where

| Path | What it holds |
|---|---|
| `lib/` | The code: `atlas_body` robot and motors, `atlas_learn` SuperMimic, `atlas_course` the basics, `atlas_dance` the dance and the choreography, `atlas_tests` the exams, `atlas_run` what the blocks call |
| `motions/` | The movements, already fitted to Atlas's body |
| `policies/` | The trained policies: `basics`, `skate`, `dance`, and `show`, the one that dances the show |
| `warehouse/` | The set of the show, the recorded take and the song |
| `cinema/` | The film: its renderer, titles, sound and cut |
| `pictures/` | The pictures of this page |

## Credits and licences

Made by **Gianluca De Novi, PhD** ([gdenovi@esacode.com](mailto:gdenovi@esacode.com)) with Claude, on EsaSim.

- **Boston Dynamics**, whose robots and dances inspired this. Atlas is their robot and their name; this project is a tribute and has no link with them.
- **Robot:** "Boston Dynamics Atlas on wheels", an independent look-alike from the EsaSim marketplace (`LICENSE_477440330`).
- **Physics:** MuJoCo and MuJoCo Warp, Apache-2.0.
- **Method:** SuperMimic, Liao et al., arXiv 2610.28480.
- **Dances:** Mixamo (Adobe), used under the Mixamo terms. The original files may not be passed on.
- **Music:** composed with ACE-Step 1.5, MIT licence.
- **3D in the browser:** three.js, MIT.

---

<sub>Built with EsaSim · MuJoCo · SuperMimic · three.js · Happy 2027</sub>

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Robotics & manipulation).

### Blueprints in this repository

- [1 · TRAIN the basics: stand, roll, walk, obstacles](blueprints/1-train-the-basics-stand-roll-walk-obstacles.json) · 4 blocks · version 3
- [2 · TEST the basics: levels and traps](blueprints/2-test-the-basics-levels-and-traps.json) · 4 blocks
- [3 · TRAIN skating: fast tracks with curves](blueprints/3-train-skating-fast-tracks-with-curves.json) · 5 blocks · version 3
- [4 · TEST the dance: every move, and when things go wrong](blueprints/4-test-the-dance-every-move-and-when-things-go-wrong.json) · 4 blocks
- [4 · TRAIN the dance: copy captured movements while skating](blueprints/4-train-the-dance-copy-captured-movements-while-skating.json) · 5 blocks · version 4
- [5 · THE SHOW: Atlas and the red button](blueprints/5-the-show-atlas-and-the-red-button.json) · 4 blocks
- [6 · THE FILM: 4K, wide and for phones](blueprints/6-the-film-4k-wide-and-for-phones.json) · 5 blocks · version 6
- [Choose the moves: pick Mixamo animations and test them](blueprints/choose-the-moves-pick-mixamo-animations-and-test-them.json) · 4 blocks
- [Lab · Can the V100 make the music](blueprints/lab-can-the-v100-make-the-music.json) · 1 block · version 1
- [Lab · Compose the show's music](blueprints/lab-compose-the-show-s-music.json) · 8 blocks · version 5
- [Lab · Fetch a training's safety copy](blueprints/lab-fetch-a-training-s-safety-copy.json) · 1 block · version 4
- [Lab · Look at the finished film](blueprints/lab-look-at-the-finished-film.json) · 1 block · version 2
- [Lab · Music: choose the style (six auditions)](blueprints/lab-music-choose-the-style-six-auditions.json) · 12 blocks · version 1
- [Lab · Music apart, to arrange the soundtrack](blueprints/lab-music-apart-to-arrange-the-soundtrack.json) · 2 blocks · version 1
- [Lab · The long soundtrack: hall, blue room, rooftop](blueprints/lab-the-long-soundtrack-hall-blue-room-rooftop.json) · 6 blocks · version 1
- [Lab · The soundtrack: big beat](blueprints/lab-the-soundtrack-big-beat.json) · 4 blocks · version 2
- [Lab · The soundtrack: slap bass, wah guitar, a melody that stays](blueprints/lab-the-soundtrack-slap-bass-wah-guitar-a-melody-that-stays.json) · 4 blocks · version 4
- [Lab · The soundtrack grows from samples 4 and 5](blueprints/lab-the-soundtrack-grows-from-samples-4-and-5.json) · 2 blocks · version 1
- [Lab · The soundtrack in one piece, best quality](blueprints/lab-the-soundtrack-in-one-piece-best-quality.json) · 2 blocks · version 1
- [Lab · The whole show in one piece, on the 3070](blueprints/lab-the-whole-show-in-one-piece-on-the-3070.json) · 2 blocks · version 2
- [Paper · Pilot: the dance learned from nothing](blueprints/paper-pilot-the-dance-learned-from-nothing.json) · 4 blocks · version 2

### Workspace blocks it uses

- [Atlas NY27 · Learn](blocks/ws-atlas-ny27-learn) · version 2
- [Atlas NY27 · Dashboard](blocks/ws-atlas-ny27-dashboard) · version 8
- [Atlas NY27 · Test](blocks/ws-atlas-ny27-test) · version 1
- [Atlas NY27 · The show in 3D](blocks/ws-atlas-ny27-warehouse-walk) · version 15
- [Atlas NY27 · Perform](blocks/ws-atlas-ny27-perform) · version 3
- [Atlas NY27 · Film](blocks/ws-atlas-ny27-film) · version 8
- [Atlas NY27 · Moves](blocks/ws-atlas-ny27-moves) · version 1
- [Atlas NY27 · Card probe](blocks/ws-atlas-ny27-card-probe) · version 1
- [Text to music](blocks/ws-text-to-music) · version 50
- [Music takes · listen, rate, download](blocks/ws-music-takes-listen-rate-download) · version 15
- [Atlas NY27 · Soundtrack](blocks/ws-atlas-ny27-soundtrack) · version 1
- [Atlas NY27 · Fetch safety copy](blocks/ws-atlas-ny27-fetch-safety-copy) · version 1
- [Atlas NY27 · Look at a film](blocks/ws-atlas-ny27-look-at-a-film) · version 3
- [Music apart: drums, bass, guitar](blocks/ws-music-apart-drums-bass-guitar) · version 1
- [Music: go on from a take](blocks/ws-music-go-on-from-a-take) · version 1
- [Atlas NY27 · Paper: learn](blocks/ws-atlas-ny27-paper-learn) · version 1

### Assets

The files the project's views draw with (3D models, textures, sounds), in [assets/](assets/):

- [LICENSE_477440330](assets/LICENSE_477440330) · 1.2 KB
- [README-2_477440330.md](assets/README-2_477440330.md) · 1.3 KB
- [README_477440330.md](assets/README_477440330.md) · 6.2 KB
- [actuator-boston-dynamics-atlas-hand.component_477440330.json](assets/actuator-boston-dynamics-atlas-hand.component_477440330.json) · 3.3 KB
- [actuator-boston-dynamics-atlas-large-hips-pitch.component_477440330.json](assets/actuator-boston-dynamics-atlas-large-hips-pitch.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-large-hips-roll.component_477440330.json](assets/actuator-boston-dynamics-atlas-large-hips-roll.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-large-hips-yaw.component_477440330.json](assets/actuator-boston-dynamics-atlas-large-hips-yaw.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-large-knees.component_477440330.json](assets/actuator-boston-dynamics-atlas-large-knees.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-large-waist.component_477440330.json](assets/actuator-boston-dynamics-atlas-large-waist.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-small-elbows.component_477440330.json](assets/actuator-boston-dynamics-atlas-small-elbows.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-small-neck.component_477440330.json](assets/actuator-boston-dynamics-atlas-small-neck.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-small-shoulders.component_477440330.json](assets/actuator-boston-dynamics-atlas-small-shoulders.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-small-wheels.component_477440330.json](assets/actuator-boston-dynamics-atlas-small-wheels.component_477440330.json) · 3.7 KB
- [actuator-boston-dynamics-atlas-small-wrists.component_477440330.json](assets/actuator-boston-dynamics-atlas-small-wrists.component_477440330.json) · 3.7 KB
- [armchair_413536033.glb](assets/armchair_413536033.glb) · 3.9 KB
- [armchair_413536033.prop.json](assets/armchair_413536033.prop.json) · 2.2 KB
- [article/atlas-blast.jpg](assets/article/atlas-blast.jpg) · 137 KB
- [article/atlas-blue.jpg](assets/article/atlas-blue.jpg) · 139 KB
- [article/atlas-button.jpg](assets/article/atlas-button.jpg) · 107 KB
- [article/atlas-cover.jpg](assets/article/atlas-cover.jpg) · 622 KB
- [article/atlas-finale.jpg](assets/article/atlas-finale.jpg) · 164 KB
- [article/atlas-press.jpg](assets/article/atlas-press.jpg) · 103 KB
- [article/atlas-splash.jpg](assets/article/atlas-splash.jpg) · 77 KB
- [article/how-it-learns.png](assets/article/how-it-learns.png) · 89 KB
- [article/whole-show.png](assets/article/whole-show.png) · 73 KB
- [atlas_wheels-blank_477440330.card.json](assets/atlas_wheels-blank_477440330.card.json) · 6.5 KB
- [atlas_wheels-blank_477440330.policy.pt](assets/atlas_wheels-blank_477440330.policy.pt) · 1.8 MB
- [atlas_wheels-drive_477440330.scene.json](assets/atlas_wheels-drive_477440330.scene.json) · 1.1 KB
- [atlas_wheels-drive_477440330.task.json](assets/atlas_wheels-drive_477440330.task.json) · 2.3 KB
- [atlas_wheels-navigate_477440330.scene.json](assets/atlas_wheels-navigate_477440330.scene.json) · 1.3 KB
- [atlas_wheels-navigate_477440330.task.json](assets/atlas_wheels-navigate_477440330.task.json) · 3.6 KB
- [atlas_wheels.lab_477440330.json](assets/atlas_wheels.lab_477440330.json) · 899 B
- [atlas_wheels.parts_477440330.json](assets/atlas_wheels.parts_477440330.json) · 2.0 KB
- [atlas_wheels_477440330.preview.glb](assets/atlas_wheels_477440330.preview.glb) · 4.0 MB
- [atlas_wheels_477440330.profile.json](assets/atlas_wheels_477440330.profile.json) · 8.0 KB
- [atlas_wheels_477440330.robot.json](assets/atlas_wheels_477440330.robot.json) · 4.0 MB
- [atlas_wheels_477440330.xml](assets/atlas_wheels_477440330.xml) · 55 KB
- [atlas_wheels__battery_lower__black_477440330.obj](assets/atlas_wheels__battery_lower__black_477440330.obj) · 123 KB
- [atlas_wheels__battery_lower__blue_477440330.obj](assets/atlas_wheels__battery_lower__blue_477440330.obj) · 60 KB
- [atlas_wheels__battery_lower__led_477440330.obj](assets/atlas_wheels__battery_lower__led_477440330.obj) · 14 KB
- [atlas_wheels__battery_upper__black_477440330.obj](assets/atlas_wheels__battery_upper__black_477440330.obj) · 123 KB
- [atlas_wheels__battery_upper__blue_477440330.obj](assets/atlas_wheels__battery_upper__blue_477440330.obj) · 60 KB
- [atlas_wheels__battery_upper__led_477440330.obj](assets/atlas_wheels__battery_upper__led_477440330.obj) · 14 KB
- [atlas_wheels__head__black_477440330.obj](assets/atlas_wheels__head__black_477440330.obj) · 448 KB
- [atlas_wheels__head__blue_477440330.obj](assets/atlas_wheels__head__blue_477440330.obj) · 132 KB
- [atlas_wheels__head__collision_477440330.stl](assets/atlas_wheels__head__collision_477440330.stl) · 15 KB
- [atlas_wheels__head__glow_477440330.obj](assets/atlas_wheels__head__glow_477440330.obj) · 169 KB
- [atlas_wheels__l_forearm__black_477440330.obj](assets/atlas_wheels__l_forearm__black_477440330.obj) · 70 KB
- [atlas_wheels__l_forearm__collision_477440330.stl](assets/atlas_wheels__l_forearm__collision_477440330.stl) · 11 KB
- [atlas_wheels__l_hand__black_477440330.obj](assets/atlas_wheels__l_hand__black_477440330.obj) · 189 KB
- [atlas_wheels__l_hand__blue_477440330.obj](assets/atlas_wheels__l_hand__blue_477440330.obj) · 141 KB
- [atlas_wheels__l_hand__collision_477440330.stl](assets/atlas_wheels__l_hand__collision_477440330.stl) · 9.1 KB
- [atlas_wheels__l_hip__black_477440330.obj](assets/atlas_wheels__l_hip__black_477440330.obj) · 96 KB
- [atlas_wheels__l_hip__collision_477440330.stl](assets/atlas_wheels__l_hip__collision_477440330.stl) · 9.8 KB
- [atlas_wheels__l_hip_yoke__black_477440330.obj](assets/atlas_wheels__l_hip_yoke__black_477440330.obj) · 87 KB
- [atlas_wheels__l_hip_yoke__blue_477440330.obj](assets/atlas_wheels__l_hip_yoke__blue_477440330.obj) · 23 KB
- [atlas_wheels__l_hip_yoke__collision_477440330.stl](assets/atlas_wheels__l_hip_yoke__collision_477440330.stl) · 11 KB
- [atlas_wheels__l_index_distal__black_477440330.obj](assets/atlas_wheels__l_index_distal__black_477440330.obj) · 44 KB
- [atlas_wheels__l_index_distal__collision_477440330.stl](assets/atlas_wheels__l_index_distal__collision_477440330.stl) · 7.3 KB
- [atlas_wheels__l_index_proximal__black_477440330.obj](assets/atlas_wheels__l_index_proximal__black_477440330.obj) · 38 KB
- and 330 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
