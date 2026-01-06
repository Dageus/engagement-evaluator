import logging
import subprocess
import paramiko
from pathlib import Path

import socket
import netifaces
import threading


import requests
from config import RobotConfig

logger = logging.getLogger(__name__)

class ElmoClient:
    PORT: int = 8001
    BASE_REMOTE_PATH: str = "/home/idmind/elmo-v2/src/static"

    def __init__(self, config: RobotConfig):
        self.reconnect_seconds = config.reconnect_seconds
        self.REQUEST_PATH = config.ip
        self.GET_REQUEST_PATH = self.REQUEST_PATH + "/status"
        self.POST_COMMAND_PATH = self.REQUEST_PATH + "/command"
        self.debug = config.debug
        self.ip = config.ip.replace("http://", "").replace("https://", "").split(":")[0]
        logger.info(f"ElmoClient initialized with IP: {self.ip}")
        

    @staticmethod
    def callback(robot_name, robot_address):
            """Callback function called when a robot is found"""
            print(f"Found robot: {robot_name} at {robot_address}")

    # @staticmethod
    # def scan_robots(models=None):
    #     """
    #     Start a background scan for robots.

    #     The first matching robot IP that replies is stored in
    #     `ElmoClient.ip`, and the scanning thread then exits cleanly.
    #     """
    #     if models is None:
    #         models = []

    #     CONTEXT = {
    #         "scanning_robots": True,
    #         # If you ever want to filter by model, use the first entry.
    #         "robot_model": models[0] if models else "",
    #     }

    #     def scan_robots_runnable():
    #         while CONTEXT["scanning_robots"]:
    #             try:
    #                 interfaces = netifaces.interfaces()
    #                 allips = []
    #                 for iface in interfaces:
    #                     try:
    #                         allips.append(netifaces.ifaddresses(iface)[netifaces.AF_INET][0]["addr"])
    #                     except Exception:
    #                         pass

    #                 msg = b"ruarobot"
    #                 for local_ip in allips:
    #                     if "127.0.0" in local_ip:
    #                         continue

    #                     sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    #                     sock.settimeout(1)
    #                     sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    #                     sock.bind((local_ip, 0))
    #                     sock.sendto(msg, ("255.255.255.255", 5000))

    #                     try:
    #                         while True:
    #                             data, address = sock.recvfrom(1024)

    #                             if b"iamarobot" not in data:
    #                                 continue

    #                             _, robot_model, robot_name, server_port = data.decode("utf-8").split(";")

    #                             # Optional model filtering
    #                             if CONTEXT["robot_model"] and robot_model != CONTEXT["robot_model"]:
    #                                 continue

    #                             ElmoClient.callback(robot_name, f"http://{address[0]}:{server_port}")
    #                             ElmoClient.ip = address[0]

    #                             # Stop scanning after the first successful discovery.
    #                             CONTEXT["scanning_robots"] = False
    #                             sock.close()
    #                             return
    #                     except socket.timeout:
    #                         sock.close()
    #             except Exception:
    #                 # Ignore transient network errors and continue scanning.
    #                 pass

    #     t = threading.Thread(target=scan_robots_runnable, daemon=True)
    #     t.start()

    def status(self):
        try:
            response = requests.get(self.GET_REQUEST_PATH)
            response.raise_for_status()
            # Additional code will only run if the request is successful

            if self.debug:
                print(response.json())

            return response.json()

        except requests.exceptions.HTTPError as error:
            print(error)

    def _scp(self, local_path: str | Path, remote_subdir: str):
        try:
            transport = paramiko.Transport((self.ip, 22))
            transport.connect(username='idmind', password='asdf')
            sftp = paramiko.SFTPClient.from_transport(transport)
            path = f'/home/idmind/elmo-v2/src/static/{remote_subdir}/' + str(Path(local_path).name)
            logger.info(f"Uploading {local_path} to {path}...")
            sftp.put(local_path, path)

            sftp.close()
            transport.close()
            logger.info("File upload successful.")
            return str(Path(local_path).name)

        except Exception as e:
            print(f"File upload failed with error: {e}")
            return None
        
        # logger.info(f"Preparing to SCP {local_path} to {remote_subdir}...")
        # local_path = Path(local_path).expanduser().resolve()
        # logger.info(f"Resolved local path: {local_path}")
        # remote_path = f"idmind@{self.ip}:{self.BASE_REMOTE_PATH}/{remote_subdir}"
        # logger.info(f"Copying {local_path} to {remote_path}...")
        # subprocess.run(
        #     ["sshpass", "-p", "asdf", "scp", "-o", "StrictHostKeyChecking=no", local_path, remote_path],
        #     check=True
        # )

        # subprocess.run(
        #     ["scp", "-r", str(local_path), remote_path],
        #     check=True,
        # )

    def upload_image(self, image_path: str | Path):
        """Upload an image or gif to static/images"""
        self._scp(image_path, "images")

        return f"{self.BASE_REMOTE_PATH}/images/{image_path}"

    def upload_video(self, video_path: str | Path):
        """Upload a video to static/videos"""
        self._scp(video_path, "videos")

        return f"{self.BASE_REMOTE_PATH}/videos/{video_path}"

    def upload_sound(self, sound_path: str | Path):
        """Upload a sound file to static/sounds"""
        return self._scp(sound_path, "sounds")

    def upload_icon(self, icon_path: str | Path):
        """Upload a 13x13 icon (image or gif) to static/icons"""
        self._scp(icon_path, "icons")

        return f"{self.BASE_REMOTE_PATH}/icons/{icon_path}"

    def enable_behavior(self, name, control):
        command = {
            "op": "enable_behaviour",
            "name": name,
            "control": control,
        }
        self.post_command(command)

    def set_pan_torque(self, control):
        command = {
            "op": "set_pan_torque",
            "control": control,
        }
        self.post_command(command)

    def set_pan(self, angle):
        command = {
            "op": "set_pan",
            "angle": angle,
        }
        self.post_command(command)

    def set_tilt_torque(self, control):
        command = {
            "op": "set_tilt_torque",
            "control": control,
        }
        self.post_command(command)

    def set_tilt(self, angle):
        command = {
            "op": "set_tilt",
            "angle": angle,
        }
        self.post_command(command)

    def play_sound(self, name):
        command = {
            "op": "play_sound",
            "name": name,
        }
        self.post_command(command)

    def play_audio(self, name):
        command = {
            "op": "play_audio",
            "name": name,
        }
        self.post_command(command)

    def set_volume(self, volume):
        command = {
            "op": "set_volume",
            "volume": volume,
        }
        self.post_command(command)

    def start_recording(self):
        command = {
            "op": "start_recording",
        }
        self.post_command(command)

    def stop_recording(self):
        command = {
            "op": "stop_recording",
        }
        self.post_command(command)

    def set_screen(self, image="", video="", text="", url=""):
        command = {
            "op": "set_screen",
            "image": image,
            "video": video,
            "text": text,
            "url": url,
        }
        self.post_command(command)

    def update_leds(self, colors):
        command = {
            "op": "update_leds",
            "colors": colors,
        }
        self.post_command(command)

    def update_leds_icon(self, name):
        command = {
            "op": "update_leds_icon",
            "name": name,
        }
        self.post_command(command)

    def start_video_recording(self):
        command = {
            "op": "start_video_recording",
        }
        self.post_command(command)

    def stop_video_recording(self):
        command = {
            "op": "stop_video_recording",
        }
        self.post_command(command)

    def reboot(self):
        command = {
            "op": "reboot",
        }
        self.post_command(command)

    def shutdown(self):
        command = {
            "op": "shutdown",
        }
        self.post_command(command)

    def post_command(self, command):
        try:
            response = requests.post(self.POST_COMMAND_PATH, json=command)
            response.raise_for_status()
            # Additional code will only run if the request is successful

            if self.debug:
                print(response.json())
        except requests.exceptions.HTTPError as error:
            print(error)
