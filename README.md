# Robonix Minecraft bot deployment

This repository assembles a Minecraft Forge client primitive, Minecraft
costmap and navigation services, the frontier exploration skill, and Robonix
system components into one autonomous Minecraft player deployment. It owns the
player body description, runtime configuration, and selected package versions.

This is a community integration and is not an official Mojang or Microsoft
product.

## Supported versions

- Minecraft Java 1.20.4
- Forge 49.2.0
- Eclipse Temurin OpenJDK 17.0.19+10
- ROS 2 Jazzy with Fast DDS
- Robonix development baseline
  `74b4ca0f7c0db3c237730321753501e12646c626`

The deployment tracks the latest Robonix development version. Compatibility
is verified again for every deployment release.

## Packages

- `syswonder/primitive-syswonder-minecraft_bot-rbnx` provides camera,
  chassis, exact perception, inventory, block breaking, and item deposit.
- `ZZJJWarth/service-minecraft-costmap-rbnx` converts depth and exact odometry
  into an occupancy grid and map pose.
- `ZZJJWarth/service-minecraft-navigation-rbnx` plans and follows bounded A*
  paths through the occupancy grid.
- `ZZJJWarth/skill-minecraft-explore-rbnx` explores reachable frontiers and
  observes the surroundings.

All runtime dependencies are selected by capability contracts through Atlas;
the repository names above identify the implementations chosen by this
deployment.

## Prerequisites

Install Robonix and run `rbnx setup` from its source root. Install ROS 2 Jazzy,
JDK 17, a Forge-compatible OpenGL environment, and access to a Minecraft
1.20.4 server. NVIDIA unattended rendering additionally requires a usable
NVIDIA driver and permission to start the configured Xorg display.

Copy the environment template and fill in the VLM credentials without
committing them:

```bash
cp .env.example .env
set -a
. ./.env
set +a
```

## Build and start

After the four package repositories publish `v0.1.0`, build and boot the
release manifest:

```bash
rbnx build -f robonix_manifest.yaml
rbnx boot -f robonix_manifest.yaml
```

For development before the first remote release, place all five repositories
as siblings under one directory and use the local manifest:

```bash
rbnx build -f robonix_manifest.local.yaml
rbnx boot -f robonix_manifest.local.yaml
```

The Forge development client joins `MC_HOST:MC_PORT`. The framebuffer viewer
is available at `http://127.0.0.1:8765`, and Scene is available at
`http://127.0.0.1:50107`.

Use `rbnx caps -v` to inspect registered capabilities and `rbnx chat` to ask
the agent to observe, navigate, interact with supported blocks, or explore.
Press Ctrl-C in the boot terminal for an orderly lifecycle shutdown. If that
terminal was lost, run:

```bash
rbnx shutdown -f robonix_manifest.yaml
```

Use `robonix_manifest.local.yaml` in the shutdown command when that was the
selected boot manifest.

## Acceptance checks

Before publishing a release, verify:

- the Minecraft client joins the selected world and the Mod command port is
  reachable only on loopback;
- RGB, depth, camera calibration, odometry, and exact block observations are
  available;
- the occupancy grid and map pose update while the player moves;
- navigation reaches a free goal and supports status and cancellation;
- exploration starts, reports status, expands the map, and cancels cleanly;
- inventory, supported block breaking, and supported item deposit succeed;
- Ctrl-C stops the client, viewer, primitive, services, skill, and system
  components without leaving their ports occupied.

Build and runtime logs are written under `rbnx-boot/logs/` and are intentionally
ignored by Git.

## Repository layout

```text
.
├── robonix_manifest.yaml        # Published remote package selection
├── robonix_manifest.local.yaml  # Local sibling-repository development
├── soma.yaml                    # Minecraft player body and capability ownership
├── minecraft_player.urdf        # Complete player URDF
├── .env.example                 # Non-secret environment template
└── README.md
```

## Provenance and license

This deployment was extracted from `examples/minecraft-mod` in
`syswonder/robonix` at commit
`e30b99b4ca606d5a3463e9c42d7df2de81d680c4`. It is distributed under the
MulanPSL-2.0 license included in this repository.
