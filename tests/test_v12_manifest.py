from pathlib import Path
import re
import unittest
import xml.etree.ElementTree as ET

import yaml


ROOT = Path(__file__).resolve().parents[1]


def load_yaml(relative_path: str) -> dict:
    with (ROOT / relative_path).open(encoding="utf-8") as stream:
        return yaml.safe_load(stream)


def _iter_sim_time_values(node: object, path: str = ""):
    if isinstance(node, dict):
        for key, value in node.items():
            current = f"{path}.{key}" if path else str(key)
            if key == "use_sim_time":
                yield current, value
            else:
                yield from _iter_sim_time_values(value, current)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from _iter_sim_time_values(item, f"{path}[{index}]")


class V12ManifestAdaptationTest(unittest.TestCase):
    def test_manifests_configure_client_gateway_for_minecraft_mod(self) -> None:
        for manifest_name in ("robonix_manifest.yaml", "robonix_manifest.local.yaml"):
            with self.subTest(manifest=manifest_name):
                manifest = load_yaml(manifest_name)
                self.assertEqual(manifest["catalog"]["version"], "0.2.0")
                gateway = next(
                    entry
                    for entry in manifest["service"]
                    if entry["name"] == "client_gateway"
                )
                self.assertEqual(
                    gateway["path"],
                    "${ROBONIX_SOURCE_PATH}/services/client_gateway",
                )
                config = gateway["config"]
                self.assertEqual(
                    config["controllers"]["minecraft_mod"],
                    {
                        "linear_x_max_mps": 0.15,
                        "linear_y_max_mps": 0.0,
                        "angular_z_max_rad_s": 0.4,
                    },
                )
                self.assertEqual(
                    config["move_limits"]["minecraft_mod"],
                    {
                        "forward_m": 0.1,
                        "rotate_deg": 10.0,
                    },
                )
                self.assertIn(
                    {
                        "owner_id": "minecraft_mod",
                        "name": "viewer",
                        "provider_id": "minecraft_mod",
                        "title": "Minecraft RGB-D",
                        "kind": "http",
                        "upstream_url": "http://127.0.0.1:8765/",
                    },
                    config["fixed_links"],
                )

    def test_catalog_manifest_uses_upstream_primitive_and_official_services(self) -> None:
        manifest = load_yaml("robonix_manifest.yaml")
        primitive = next(
            entry
            for entry in manifest["primitive"]
            if entry["name"] == "minecraft_mod"
        )
        self.assertEqual(
            primitive["url"],
            "https://github.com/syswonder/primitive-syswonder-minecraft_bot-rbnx",
        )
        self.assertEqual(primitive["branch"], "main")
        self.assertTrue(primitive["config"]["use_sim_time"])
        self.assertEqual(
            primitive["config"]["intrinsics_topic"],
            "/minecraft/camera/camera_info",
        )
        self.assertEqual(primitive["config"]["cmd_vel_topic"], "/cmd_vel")

        services = {entry["name"]: entry for entry in manifest["service"]}
        self.assertIn("mapping", services)
        self.assertIn("nav2", services)
        self.assertNotIn("minecraft_costmap", services)
        self.assertNotIn("minecraft_navigation", services)
        self.assertEqual(
            services["mapping"]["url"],
            "https://github.com/syswonder/service-map-rbnx",
        )
        self.assertEqual(
            services["nav2"]["url"],
            "https://github.com/syswonder/service-navigation-rbnx",
        )

        skills = {entry["name"]: entry for entry in manifest["skill"]}
        self.assertIn("explore", skills)
        self.assertNotIn("minecraft_explore", skills)
        self.assertEqual(
            skills["explore"]["url"],
            "https://github.com/syswonder/skill-explore-rbnx",
        )

    def test_use_sim_time_is_consistent_across_manifests_and_nav2(self) -> None:
        for manifest_name in ("robonix_manifest.yaml", "robonix_manifest.local.yaml"):
            with self.subTest(manifest=manifest_name):
                manifest = load_yaml(manifest_name)
                primitive = next(
                    e for e in manifest["primitive"] if e["name"] == "minecraft_mod"
                )
                services = {e["name"]: e for e in manifest["service"]}
                self.assertIs(primitive["config"]["use_sim_time"], True)
                self.assertIs(services["mapping"]["config"]["use_sim_time"], True)
                self.assertIs(services["nav2"]["config"]["use_sim_time"], True)

        nav2_params = load_yaml("config/nav2_params.minecraft.yaml")
        sim_times = list(_iter_sim_time_values(nav2_params))
        self.assertTrue(sim_times)
        for path, value in sim_times:
            with self.subTest(nav2_param=path):
                self.assertIs(value, True)

    def test_env_example_defines_robonix_source_path(self) -> None:
        env_text = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("ROBONIX_SOURCE_PATH=", env_text)

    def test_repo_configs_avoid_hardcoded_local_environment_and_save_paths(self) -> None:
        for manifest_name in ("robonix_manifest.yaml", "robonix_manifest.local.yaml"):
            with self.subTest(manifest=manifest_name):
                manifest = load_yaml(manifest_name)
                env = manifest.get("env", {})
                self.assertNotIn("ROS_DISTRO", env)
                self.assertNotIn("RBNX_MINECRAFT_ROS_SETUP", env)

        scan_paths = [
            ROOT / "robonix_manifest.yaml",
            ROOT / "robonix_manifest.local.yaml",
            ROOT / "soma.yaml",
            ROOT / ".env.example",
            *sorted(p for p in (ROOT / "config").iterdir() if p.is_file()),
        ]
        forbidden = ("54090", "/home/", ".local.json", "elevator\u2014impl")
        for path in scan_paths:
            text = path.read_text(encoding="utf-8")
            for marker in forbidden:
                with self.subTest(file=path.name, marker=marker):
                    self.assertNotIn(marker, text)

    def test_local_manifest_mirrors_catalog_with_official_sibling_paths(self) -> None:
        catalog = load_yaml("robonix_manifest.yaml")
        local = load_yaml("robonix_manifest.local.yaml")

        self.assertEqual(local["env"], catalog["env"])
        self.assertEqual(local["system"], catalog["system"])

        expected_paths = {
            "primitive": {
                "minecraft_mod": "../primitive-syswonder-minecraft_bot-rbnx",
            },
            "service": {
                "mapping": "../service-map-rbnx",
                "nav2": "../service-navigation-rbnx",
                "client_gateway": "${ROBONIX_SOURCE_PATH}/services/client_gateway",
            },
            "skill": {
                "explore": "../skill-explore-rbnx",
            },
        }
        for section, paths in expected_paths.items():
            with self.subTest(section=section):
                catalog_entries = {e["name"]: e for e in catalog[section]}
                local_entries = {e["name"]: e for e in local[section]}
                self.assertEqual(set(local_entries), set(paths))
                self.assertEqual(set(catalog_entries), set(paths))
                for name, expected_path in paths.items():
                    self.assertEqual(local_entries[name]["path"], expected_path)
                    self.assertEqual(
                        local_entries[name]["config"],
                        catalog_entries[name]["config"],
                    )

    def test_manifest_referenced_files_exist(self) -> None:
        manifest = load_yaml("robonix_manifest.yaml")
        soma_path = ROOT / manifest["system"]["soma"]["robot_yaml"]
        self.assertTrue(soma_path.is_file())
        soma = load_yaml(manifest["system"]["soma"]["robot_yaml"])
        urdf_path = ROOT / soma["urdf"]["path"]
        self.assertTrue(urdf_path.is_file())

        for section in ("primitive", "service", "skill"):
            for entry in manifest[section]:
                config = entry.get("config", {})
                for key in ("params_file", "bt_xml_file"):
                    if key in config:
                        with self.subTest(
                            entry=entry["name"], key=key, path=config[key]
                        ):
                            self.assertTrue((ROOT / config[key]).is_file())

    def test_nav2_params_tokens_frames_heights_and_dwb_limits(self) -> None:
        expected_tokens = {
            "__ROBONIX_MAP_TOPIC__",
            "__ROBONIX_ODOM_TOPIC__",
            "__ROBONIX_SCAN_TOPIC__",
            "__ROBONIX_FOOTPRINT__",
            "__ROBONIX_BT_XML__",
        }
        text = (ROOT / "config/nav2_params.minecraft.yaml").read_text(
            encoding="utf-8"
        )
        found_tokens = set(re.findall(r"__ROBONIX_[A-Z0-9_]+__", text))
        self.assertEqual(found_tokens, expected_tokens)

        params = yaml.safe_load(text)
        manifest = load_yaml("robonix_manifest.yaml")
        mapping_cfg = next(
            e for e in manifest["service"] if e["name"] == "mapping"
        )["config"]
        soma = load_yaml("soma.yaml")
        urdf_root = ET.parse(ROOT / "minecraft_player.urdf").getroot()
        urdf_links = {link.attrib["name"] for link in urdf_root.findall("link")}

        bt_nav = params["bt_navigator"]["ros__parameters"]
        behavior = params["behavior_server"]["ros__parameters"]
        local = params["local_costmap"]["local_costmap"]["ros__parameters"]
        global_ = params["global_costmap"]["global_costmap"]["ros__parameters"]
        follow_path = params["controller_server"]["ros__parameters"]["FollowPath"]

        base_frame = "minecraft_view_base"
        odom_frame = "minecraft_odom"
        self.assertEqual(soma["urdf"]["root_link"], base_frame)
        self.assertEqual(soma["robot"]["footprint"]["base_frame"], base_frame)
        self.assertIn(base_frame, urdf_links)
        self.assertEqual(mapping_cfg["base_frame"], base_frame)
        self.assertEqual(mapping_cfg["odom_frame"], odom_frame)
        self.assertEqual(bt_nav["robot_base_frame"], base_frame)
        self.assertEqual(bt_nav["global_frame"], "map")
        self.assertEqual(behavior["robot_base_frame"], base_frame)
        self.assertEqual(behavior["global_frame"], odom_frame)
        self.assertEqual(local["global_frame"], odom_frame)
        self.assertEqual(global_["global_frame"], "map")
        self.assertEqual(local["robot_base_frame"], base_frame)
        self.assertEqual(global_["robot_base_frame"], base_frame)

        for costmap_name, costmap in (("local", local), ("global", global_)):
            with self.subTest(costmap=costmap_name):
                scan = costmap["obstacle_layer"]["scan"]
                self.assertLessEqual(scan["min_obstacle_height"], -64.0)
                self.assertGreaterEqual(scan["max_obstacle_height"], 320.0)

        self.assertIs(type(local["width"]), int)
        self.assertIs(type(local["height"]), int)
        self.assertGreater(follow_path["min_speed_xy"], 0.0)
        self.assertGreater(follow_path["min_speed_theta"], 0.0)

    def test_navigation_bt_xml_matches_nav2_plugins_and_recovery_nodes(self) -> None:
        root = ET.parse(ROOT / "config/navigate_to_pose.minecraft.xml").getroot()
        nav2 = load_yaml("config/nav2_params.minecraft.yaml")
        recovery = root.find(".//RecoveryNode[@name='NavigateRecovery']")
        self.assertIsNotNone(recovery)
        compute = recovery.find(".//ComputePathToPose")
        follow = recovery.find(".//FollowPath")
        self.assertIsNotNone(compute)
        self.assertIsNotNone(follow)
        self.assertIn(
            compute.attrib["planner_id"],
            nav2["planner_server"]["ros__parameters"]["planner_plugins"],
        )
        self.assertIn(
            follow.attrib["controller_id"],
            nav2["controller_server"]["ros__parameters"]["controller_plugins"],
        )
        self.assertIsNotNone(recovery.find(".//Spin"))
        self.assertIsNotNone(recovery.find(".//BackUp"))

    def test_rtabmap_params_match_manifest_and_doorway_height_band(self) -> None:
        params = load_yaml("config/rtabmap_params.minecraft.yaml")
        for key, value in params.items():
            with self.subTest(param=key):
                self.assertIsInstance(value, (bool, int, float, str))

        self.assertNotIn("Grid/Sensor", params)
        self.assertNotIn("Grid/FromDepth", params)
        self.assertIs(params["Grid/NormalsSegmentation"], False)
        self.assertLess(params["Grid/MinGroundHeight"], -1.62)
        self.assertGreater(params["Grid/MaxGroundHeight"], -1.62)
        self.assertLess(
            params["Grid/MaxGroundHeight"], params["Grid/MaxObstacleHeight"]
        )
        self.assertGreater(params["Grid/MaxObstacleHeight"], 0.18)
        self.assertLess(params["Grid/MaxObstacleHeight"], 0.38)
        self.assertEqual(params["Grid/FootprintLength"], 0.6)
        self.assertEqual(params["Grid/FootprintWidth"], 0.6)
        self.assertEqual(params["Reg/Strategy"], 0)


if __name__ == "__main__":
    unittest.main()
