<!-- esasim: cover -->
![Atlas NY27](assets/cover.svg)
<!-- /esasim: cover -->

# Atlas NY27

A robot on two wheels learns, only in simulation, to keep its balance, cross an obstacle course and dance. Then it performs a two-minute show for New Year 2027. **It is a tribute to the tremendous work done at Boston Dynamics.** Independent project, not made or endorsed by them; the robot is the marketplace's "Boston Dynamics Atlas on wheels", a look-alike.

## What to open

| Flow | What it does |
| --- | --- |
| **5 · THE SHOW** | Night patrol in a warehouse, the warehouse blows away, a dance on a skyscraper's roof, the red button, countdown, fireworks. Press *Start the show*, with sound. |
| **Choose the moves** | See every Mixamo movement on Atlas, put a dance together, test it in simulation. |
| **1 · TRAIN the basics** | Stand, roll, walk, skate, cross the obstacle course. Live view while it learns. |
| **2 · TEST the basics** | Skills, the course, a course it has never seen, traps, bad conditions and moving ground, level by level. |
| **3 · TRAIN the dance** | Copy captured human movements while balancing. |
| **4 · TEST the dance** | Every move and the whole show, beside the dancer it copies; then shoved, with weak motors, with extra weight. |

Run them in the order 1, 2, 3, 4, 5. Flow 2 needs the policy of flow 1; flows 4, 5 and *Choose the moves* need the policy of flow 3. The policies are kept in `policies/`.

## How it learns

**SuperMimic**: the robots practise in MuJoCo (2,048 at once), a neural network learns to predict what their bodies do next, and the policy improves by practising inside that prediction. The training is counted in rounds, not minutes: when the GPU is shared it takes longer and learns the same.

The legs and wheels work together. On smooth ground it rolls; where the step is too tall for a 12 cm wheel it lifts its legs; it can also do both and skate.

## What it senses

- **Head**: depth camera and lidar, as a map of 45 points of ground from 0.3 m behind to 1.1 m ahead. The map is a few centimetres off, drifts and is noisy, as real ones are. The step seen in that map is what makes it lift its legs; nobody tells it where the obstacles are.
- **Pelvis**: inertial unit; with the wheels' odometry, its speed.
- **Joints**: encoders and torque sensors in the 20 motors it commands.
- **Wheels**: load, so it knows which one is on the ground.

The dots in the views are what the head measures: green where it can roll, yellow when it sees a step.

## What is simulated and what is drawn

Atlas's movement is always a full physics simulation driven by the trained policy; the show keeps the best of 64 attempts and says how many stayed up. The warehouse, the city, the button's pedestal, the drones and the fireworks are drawn around it. *Preview* in *Choose the moves* is without physics, and says so.

## Files

- `lib/`: the code. `atlas_body` robot and motors, `atlas_learn` SuperMimic, `atlas_course` the basics, `atlas_dance` the dance and the show's choreography, `atlas_tests` the exams, `atlas_run` what the blocks call.
- `motions/`: the movements already fitted to Atlas's body. The original Mixamo files are not included, because Mixamo does not allow passing them on.
- `music/`: the show's soundtrack, composed with ACE-Step 1.5 (MIT licence) in the flow *Lab · Compose the show's music*.

<!-- esasim: files of the project -->

---

An [EsaSim](https://esacode.com/) project of the workspace Gianluca De Novi's workspace (Robotics & manipulation).

### Blueprints in this repository

- [1 · TRAIN the basics: stand, roll, walk, obstacles](blueprints/1-train-the-basics-stand-roll-walk-obstacles.json) · 4 blocks · version 3
- [2 · TEST the basics: levels and traps](blueprints/2-test-the-basics-levels-and-traps.json) · 4 blocks
- [3 · TRAIN skating: fast tracks with curves](blueprints/3-train-skating-fast-tracks-with-curves.json) · 4 blocks · version 1
- [4 · TEST the dance: every move, and when things go wrong](blueprints/4-test-the-dance-every-move-and-when-things-go-wrong.json) · 4 blocks
- [4 · TRAIN the dance: copy captured movements while skating](blueprints/4-train-the-dance-copy-captured-movements-while-skating.json) · 5 blocks · version 1
- [5 · THE SHOW: Atlas and the red button](blueprints/5-the-show-atlas-and-the-red-button.json) · 4 blocks
- [6 · THE FILM: rendered like cinema](blueprints/6-the-film-rendered-like-cinema.json) · 5 blocks · version 1
- [Choose the moves: pick Mixamo animations and test them](blueprints/choose-the-moves-pick-mixamo-animations-and-test-them.json) · 4 blocks
- [Lab · Compose the show's music](blueprints/lab-compose-the-show-s-music.json) · 8 blocks · version 5
- [Lab · Fetch a training's safety copy](blueprints/lab-fetch-a-training-s-safety-copy.json) · 1 block · version 2
- [Lab · Music: choose the style (six auditions)](blueprints/lab-music-choose-the-style-six-auditions.json) · 12 blocks · version 1
- [Lab · The soundtrack: big beat](blueprints/lab-the-soundtrack-big-beat.json) · 6 blocks · version 1

### Workspace blocks it uses

- [Atlas NY27 · Learn](blocks/ws-atlas-ny27-learn) · version 2
- [Atlas NY27 · Dashboard](blocks/ws-atlas-ny27-dashboard) · version 5
- [Atlas NY27 · Test](blocks/ws-atlas-ny27-test) · version 1
- [Atlas NY27 · Perform](blocks/ws-atlas-ny27-perform) · version 3
- [Atlas NY27 · Stage](blocks/ws-atlas-ny27-stage) · version 1
- [Atlas NY27 · Film](blocks/ws-atlas-ny27-film) · version 1
- [Atlas NY27 · Moves](blocks/ws-atlas-ny27-moves) · version 1
- [Text to music](blocks/ws-text-to-music) · version 50
- [Music takes · listen, rate, download](blocks/ws-music-takes-listen-rate-download) · version 15
- [Atlas NY27 · Soundtrack](blocks/ws-atlas-ny27-soundtrack) · version 1
- [Atlas NY27 · Fetch safety copy](blocks/ws-atlas-ny27-fetch-safety-copy) · version 1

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
- [atlas_wheels__l_index_proximal__collision_477440330.stl](assets/atlas_wheels__l_index_proximal__collision_477440330.stl) · 4.2 KB
- [atlas_wheels__l_middle_distal__black_477440330.obj](assets/atlas_wheels__l_middle_distal__black_477440330.obj) · 36 KB
- [atlas_wheels__l_middle_distal__collision_477440330.stl](assets/atlas_wheels__l_middle_distal__collision_477440330.stl) · 8.7 KB
- [atlas_wheels__l_middle_proximal__black_477440330.obj](assets/atlas_wheels__l_middle_proximal__black_477440330.obj) · 31 KB
- [atlas_wheels__l_middle_proximal__collision_477440330.stl](assets/atlas_wheels__l_middle_proximal__collision_477440330.stl) · 5.9 KB
- [atlas_wheels__l_shin__black_477440330.obj](assets/atlas_wheels__l_shin__black_477440330.obj) · 242 KB
- [atlas_wheels__l_shin__collision_477440330.stl](assets/atlas_wheels__l_shin__collision_477440330.stl) · 14 KB
- [atlas_wheels__l_shoulder__black_477440330.obj](assets/atlas_wheels__l_shoulder__black_477440330.obj) · 137 KB
- [atlas_wheels__l_shoulder__collision_477440330.stl](assets/atlas_wheels__l_shoulder__collision_477440330.stl) · 8.5 KB
- and 236 more

Keys pasted in blocks (secret settings) are not saved here, nor are the team and the results of runs.
