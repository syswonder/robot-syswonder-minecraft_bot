# Robonix Minecraft bot deployment

This repository assembles a Minecraft Forge client primitive, generic Robonix
mapping and navigation services, the frontier exploration skill, and Robonix
system components into one autonomous Minecraft player deployment. It owns the
player body description, runtime configuration, and selected package versions.

This is a community integration and is not an official Mojang or Microsoft
product.

## Supported versions

- Minecraft Java 1.20.4
- Forge 49.2.0
- Eclipse Temurin OpenJDK 17.0.19+10
- ROS 2 Jazzy with Fast DDS
- Current `syswonder/robonix` development version

The deployment tracks the latest Robonix development version. Compatibility
is verified again for every deployment release.

## Packages

- `syswonder/primitive-syswonder-minecraft_bot-rbnx` (`main`) provides camera,
  chassis, Twist control, LiDAR, exact perception, live player state,
  inventory, automatic aiming, block breaking, and item deposit.
- `syswonder/service-map-rbnx` (`main`) runs RTAB-Map using the collision
  LaserScan, RGB-D camera streams, and Minecraft odometry to publish an
  occupancy grid and map pose.
- `syswonder/service-navigation-rbnx` (`main`) runs Nav2 with the
  deployment-owned Minecraft costmap, controller, and behavior-tree settings.
- `client_gateway` (loaded from `${ROBONIX_SOURCE_PATH}/services/client_gateway`)
  exposes bounded manual control limits and the Minecraft RGB-D viewer link.
- `syswonder/skill-explore-rbnx` (`main`) explores reachable frontiers using
  the `frontier_greedy` strategy.

All runtime dependencies are selected by capability contracts through Atlas;
the repository names above identify the implementations chosen by this
deployment.

## Prerequisites

Install a Rust toolchain, ROS 2 Jazzy, JDK 17, a Forge-compatible OpenGL
environment, and Git. The bot also needs access to a Minecraft 1.20.4 server.
NVIDIA unattended rendering additionally requires a usable NVIDIA driver and
permission to start the configured Xorg display.

## Quick start

### 1. Install Robonix

The following commands install the current `syswonder/robonix` development
version. Skip this step when it is already installed and registered with
`rbnx setup`.

```bash
git clone --recursive https://github.com/syswonder/robonix.git
cd robonix
curl -LsSf https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
make install
cd ..
```

### 2. Clone and configure the deployment

Only this repository is required (alongside your Robonix checkout referenced by
`ROBONIX_SOURCE_PATH` for `client_gateway`). `rbnx build` downloads the
selected remote primitive, service, and skill packages from `robonix_manifest.yaml`.

```bash
git clone https://github.com/syswonder/robot-syswonder-minecraft_bot.git
cd robot-syswonder-minecraft_bot
cp .env.example .env
```

Edit `.env` before continuing. At minimum, set `VLM_API_KEY`, point
`JAVA17_HOME` at a Temurin 17 installation, set `MC_HOST` and `MC_PORT` to the
Minecraft server, and ensure `ROBONIX_SOURCE_PATH` points to your Robonix source
tree so `client_gateway` can be resolved. Keep the provided ROS 2 Jazzy setup
path on Ubuntu 24.04 (Python 3.12); if you run a different ROS 2 distribution
(such as Ubuntu 26.04 with ROS 2 Lyrical), update `RBNX_MINECRAFT_ROS_SETUP` in
`.env`. After a system Python upgrade, rebuild the package virtual environments
before booting. Set `RBNX_MINECRAFT_USE_NVIDIA=1` for rootless off-screen
rendering alongside the local desktop. This requires the native Xorg binary and
NVIDIA Xorg/GLX modules; it does not require sudo. An off-screen display is
started automatically, or can be kept running with the primitive's
`scripts/run-nvidia-display.sh`.

Load the environment and check the two required runtime installations:

```bash
set -a
. ./.env
set +a
"$JAVA17_HOME/bin/java" -version
test -f "$RBNX_MINECRAFT_ROS_SETUP"
test -d "$ROBONIX_SOURCE_PATH/services/client_gateway"
```

### 3. Build and start

Build and start the deployment from `robonix_manifest.yaml`:

```bash
rbnx build -f robonix_manifest.yaml
rbnx boot -f robonix_manifest.yaml
```

The build succeeds when its summary reports zero failed packages. The Forge
client then joins `MC_HOST:MC_PORT`; the framebuffer viewer is available at
`http://127.0.0.1:8765`, RTAB-Map web UI at `http://127.0.0.1:8091`, and Scene
at `http://127.0.0.1:50107`.

### 4. Verify and stop

In another terminal with the same `.env` loaded, inspect the registered
capabilities or start a chat session:

```bash
rbnx caps -v
rbnx chat
```

`rbnx chat` is optional. With the default
`RBNX_MINECRAFT_CHAT_ENABLED=1`, an authorized server player can use
`@bot <instruction>` directly in Minecraft. The bot acknowledges the request,
reports throttled progress, and posts the final answer in server chat. Use
`@bot stop` to cancel that player's active turn. On shared servers, configure
`RBNX_MINECRAFT_CHAT_ALLOWED_PLAYERS` with comma-separated player UUIDs or
exact names.

Press Ctrl-C in the boot terminal for an orderly lifecycle shutdown. If that
terminal was lost, load `.env` and run:

```bash
rbnx shutdown -f robonix_manifest.yaml
```

## Local development

To test unpublished changes, place sibling checkouts of the official
repositories (`primitive-syswonder-minecraft_bot-rbnx`, `service-map-rbnx`,
`service-navigation-rbnx`, and `skill-explore-rbnx`) next to this directory
and use `robonix_manifest.local.yaml`, which mirrors `robonix_manifest.yaml`
with relative `path:` entries:

```bash
rbnx build -f robonix_manifest.local.yaml
rbnx boot -f robonix_manifest.local.yaml
```

Stop that deployment with its matching manifest:

```bash
rbnx shutdown -f robonix_manifest.local.yaml
```

The deployment-owned configuration files under `config/` describe the Minecraft
player's mapping and navigation behavior:

- `config/rtabmap_params.minecraft.yaml`: RTAB-Map occupancy-grid height band
  and registration parameters for the eye-height `minecraft_view_base` frame.
- `config/nav2_params.minecraft.yaml`: Nav2 frames, footprint tokens, 0.25 m
  costmaps, Rotation Shim + DWB controller settings, and velocity limits.
- `config/navigate_to_pose.minecraft.xml`: Nav2 behavior tree retaining a
  committed path per attempt with bounded clear/spin/back-up/wait recovery.

Run the self-contained manifest and configuration tests with:

```bash
python3 -m unittest discover -s tests -v
```

## Acceptance checks

Before publishing a release, verify:

- the Minecraft client joins the selected world and the Mod command port is
  reachable only on loopback;
- RGB, depth, camera calibration, LiDAR, odometry, and exact block observations
  are available;
- the occupancy grid and map pose update while the player moves;
- navigation reaches a free goal and supports status and cancellation;
- exploration starts, reports status, expands the map, and cancels cleanly;
- inventory, supported block breaking, and supported item deposit succeed;
- addressed server chat reaches Liaison and returns progress/final text without
  running `rbnx chat`;
- Ctrl-C stops the client, viewer, primitive, services, skill, and system
  components without leaving their ports occupied.

Build and runtime logs are written under `rbnx-boot/logs/` and are intentionally
ignored by Git.

## Repository layout

```text
.
├── robonix_manifest.yaml        # Published package selection
├── robonix_manifest.local.yaml  # Local sibling-repository development
├── config/
│   ├── nav2_params.minecraft.yaml
│   ├── navigate_to_pose.minecraft.xml
│   └── rtabmap_params.minecraft.yaml
├── soma.yaml                    # Minecraft player body and capability ownership
├── minecraft_player.urdf        # Complete player URDF
├── tests/
│   └── test_v12_manifest.py     # Self-contained manifest and config checks
├── .env.example                 # Non-secret environment template
├── assets/
│   └── robot.jpg                # Robot preview image
├── LICENSE                      # MulanPSL-2.0 license
└── README.md
```

## Provenance and license

This deployment was extracted from `examples/minecraft-mod` in
`syswonder/robonix` at commit
`e30b99b4ca606d5a3463e9c42d7df2de81d680c4`. It is distributed under the
MulanPSL-2.0 license included in this repository.
