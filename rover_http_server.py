#!/usr/bin/env python3
"""Ubuntu 24.04 / Orange Pi 5 用: Rover START/STOP HTTP サーバー."""

import argparse
import json
import os
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# ROS2 (rclpy) が使える環境なら有効化、なければドライランで動かす
ROS2_AVAILABLE = False
try:
    import rclpy
    from rclpy.node import Node
    from std_msgs.msg import String
    ROS2_AVAILABLE = True
except ImportError:
    rclpy = None
    Node = None
    String = None


class RoverBridge:
    """HTTP 受信コマンドを ROS2 トピック（または標準出力ログ）へ渡すブリッジ."""

    def __init__(self, topic: str, enable_ros2: bool):
        self._lock = threading.Lock()
        self._state = "STOP"
        self._last_updated = None
        self._topic = topic
        self._node = None
        self._pub = None
        self._spin_thread = None

        if enable_ros2 and ROS2_AVAILABLE:
            try:
                if not rclpy.ok():
                    rclpy.init()
                self._node = Node("rover_http_bridge")
                self._pub = self._node.create_publisher(String, topic, 10)
                self._spin_thread = threading.Thread(
                    target=rclpy.spin, args=(self._node,), daemon=True
                )
                self._spin_thread.start()
                print(f"[ROS2] Publisher enabled on topic: {topic}")
            except Exception as exc:
                print(f"[ROS2] Init failed, fallback to dry-run: {exc}")
                self._node = None
                self._pub = None
        else:
            print("[ROS2] Running in dry-run mode (no rclpy publish)")

    def handle_command(self, command: str) -> dict:
        cmd = command.upper()
        if cmd not in ("START", "STOP"):
            raise ValueError("command must be START or STOP")

        now_iso = datetime.now().astimezone().isoformat(timespec="seconds")
        with self._lock:
            self._state = cmd
            self._last_updated = now_iso

            if self._pub is not None and self._node is not None:
                msg = String()
                msg.data = cmd
                self._pub.publish(msg)
                self._node.get_logger().info(f"Published {cmd} -> {self._topic}")

        print(f"[{now_iso}] CMD={cmd} (ros2_pub={self._pub is not None})")
        return {
            "status": "ok",
            "state": self._state,
            "updated_at": now_iso,
            "ros2_published": self._pub is not None,
        }

    def get_status(self) -> dict:
        with self._lock:
            return {
                "status": "ok",
                "state": self._state,
                "updated_at": self._last_updated,
                "ros2_published": self._pub is not None,
            }

    def shutdown(self) -> None:
        if self._node is not None:
            try:
                self._node.destroy_node()
            except Exception:
                pass
        if ROS2_AVAILABLE and rclpy is not None and rclpy.ok():
            try:
                rclpy.shutdown()
            except Exception:
                pass


def make_handler(bridge: RoverBridge):
    class RoverHandler(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path == "/status":
                self._send_json(200, bridge.get_status())
            else:
                self._send_json(404, {"error": "not found"})

        def do_POST(self) -> None:
            if self.path != "/control":
                self._send_json(404, {"error": "not found"})
                return

            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(400, {"error": "invalid content-length"})
                return

            raw = self.rfile.read(length).decode("utf-8", errors="replace") if length > 0 else "{}"
            try:
                payload = json.loads(raw)
                command = str(payload.get("command", "")).strip().upper()
            except json.JSONDecodeError:
                self._send_json(400, {"error": "invalid json"})
                return

            try:
                result = bridge.handle_command(command)
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
                return

            self._send_json(200, result)

        def log_message(self, fmt: str, *args) -> None:
            # 必要に応じてアクセスログを出したい場合は print(fmt % args) に変更
            return

    return RoverHandler


def main() -> None:
    parser = argparse.ArgumentParser(description="Rover HTTP Control Server")
    parser.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    parser.add_argument("--port", type=int, default=8080, help="Listen port (default: 8080)")
    parser.add_argument("--topic", default="/mission_command", help="ROS2 String topic")
    parser.add_argument(
        "--no-ros2",
        action="store_true",
        help="Disable rclpy publishing even if sourced",
    )
    args = parser.parse_args()

    enable_ros2 = not args.no_ros2 and (os.environ.get("ROS_DISTRO") is not None)
    bridge = RoverBridge(topic=args.topic, enable_ros2=enable_ros2)

    server = ThreadingHTTPServer((args.host, args.port), make_handler(bridge))
    print(f"Listening on http://{args.host}:{args.port} (POST /control, GET /status)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        server.shutdown()
        server.server_close()
        bridge.shutdown()


if __name__ == "__main__":
    main()
    