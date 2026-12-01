#!/usr/bin/env python3
"""Module dieu khien tay robot TRON 2 (cau hinh 2 tay) qua WebSocket SDK.

Robot phai o che do High-Level Dev (den xanh lo). Cai dat: pip3 install websocket-client

Vi du:
    from tron2_arm import Tron2
    r = Tron2()                                   # ket noi ws://10.192.1.2:5000, tu lay SN robot
    pose = r.get_pose()                           # vi tri + huong 2 dau tay
    r.move_arm("right", [0.40, -0.20, -0.30])     # dua dau tay phai toi (x, y, z) met, giu nguyen huong
    r.gripper("right", 0)                         # dong kep phai
    r.movej(home_joints, time_s=5)                # ve tu the theo goc khop
"""

import json
import math
import time
import uuid

# Vung voi toi cua dau tay khi dung movep (met), theo TRON 2 SDK Development Guide muc 3.6.3
REACH = {
    "left":  {"x": (0.250, 0.732), "y": (-0.213, 0.900), "z": (-0.673, 0.500)},
    "right": {"x": (0.250, 0.732), "y": (-0.900, 0.213), "z": (-0.673, 0.500)},
}
# Gioi han goc khop cho movej (rad): tay trai 7 khop roi tay phai 7 khop
JOINT_MIN = [-3.14159, -0.261799, -3.66519, -2.61799, -1.74533, -0.7505, -0.7505,
             -3.14159, -2.96706, -1.48353, -2.61799, -1.39626, -0.7505, -0.7505]
JOINT_MAX = [2.60054, 2.96706, 1.48353, 0.523599, 1.39626, 0.7505, 0.7505,
             2.60054, 0.261799, 3.66519, 0.523599, 1.74533, 0.7505, 0.7505]


class RobotError(Exception):
    pass


class Tron2:
    def __init__(self, ip="10.192.1.2", port=5000, accid=None, timeout=5.0, conn=None, verbose=True):
        """conn: dung de thu nghiem (truyen ket noi gia); binh thuong de None."""
        self.timeout = timeout
        self.verbose = verbose
        if conn is None:
            try:
                import websocket  # websocket-client
            except ImportError:
                raise SystemExit("Thieu thu vien: pip3 install websocket-client")
            url = f"ws://{ip}:{port}"
            try:
                conn = websocket.create_connection(url, timeout=timeout)
            except Exception as e:
                raise SystemExit(f"Khong ket noi duoc {url}: {e}\n"
                                 "Kiem tra: noi Wi-Fi/LAN robot, ping 10.192.1.2")
        self.ws = conn
        self.accid = accid or self._wait_accid()
        self.info = {}
        self._log(f"Da ket noi robot {self.accid}")

    # ------------------------------------------------------------ giao tiep
    def _log(self, s):
        if self.verbose:
            print(s)

    def _recv(self):
        msg = json.loads(self.ws.recv())
        if msg.get("title") == "notify_robot_info":
            self.info = msg.get("data", {})
        return msg

    def _wait_accid(self):
        end = time.time() + self.timeout
        while time.time() < end:
            msg = self._recv()
            if msg.get("title") == "notify_robot_info":
                return msg["accid"]
        raise SystemExit("Khong nhan duoc SN robot (notify_robot_info). Dung accid=...")

    def request(self, title, data=None, timeout=None, expect_reply=True):
        """Gui request_xxx, cho response co cung guid. Tra ve data cua response."""
        guid = uuid.uuid4().hex
        self.ws.send(json.dumps({
            "accid": self.accid, "title": title,
            "timestamp": int(time.time() * 1000), "guid": guid, "data": data or {},
        }))
        if not expect_reply:
            return {}
        end = time.time() + (timeout or self.timeout)
        while time.time() < end:
            msg = self._recv()
            if msg.get("guid") == guid:
                return msg.get("data", {})
            if msg.get("title") == "notify_invalid_request":
                raise RobotError(f"{title}: robot bao lenh sai dinh dang")
        raise RobotError(f"{title}: robot khong tra loi sau {timeout or self.timeout}s")

    def _check(self, title, resp):
        res = resp.get("result")
        if res != "success":
            hint = " (chuyen robot sang High-Level Dev)" if res == "fail_is_not_develop_mode" else ""
            raise RobotError(f"{title}: {res}{hint}")
        return resp

    def close(self):
        self.ws.close()

    # ------------------------------------------------------------ doc trang thai
    def get_pose(self):
        """{'left': {'pos':[x,y,z], 'quat':[w,x,y,z]}, 'right': {...}}"""
        d = self._check("get_move_pose", self.request("request_get_move_pose"))
        return {"left": {"pos": list(d["left_position"]), "quat": list(d["left_quat"])},
                "right": {"pos": list(d["right_position"]), "quat": list(d["right_quat"])}}

    def get_joints(self):
        """16 gia tri: 14 khop tay (trai 7, phai 7) + 2 gia tri cuoi."""
        d = self._check("get_joint_state", self.request("request_get_joint_state"))
        return list(d["q"])

    # ------------------------------------------------------------ di chuyen
    @staticmethod
    def check_reach(arm, pos):
        """Tra ve None neu trong vung voi toi, nguoc lai tra ve chuoi loi."""
        for axis, v in zip("xyz", pos):
            lo, hi = REACH[arm][axis]
            if not lo <= v <= hi:
                return f"tay {arm}: {axis}={v:.3f} ngoai vung [{lo}, {hi}]"
        return None

    def movej(self, joints14, time_s=5.0, wait=True):
        """Dua 14 khop tay toi goc tuyet doi (rad) trong time_s giay."""
        joints14 = [float(j) for j in joints14[:14]]
        if len(joints14) != 14:
            raise RobotError("movej can dung 14 gia tri")
        for i, (j, lo, hi) in enumerate(zip(joints14, JOINT_MIN, JOINT_MAX)):
            if not lo <= j <= hi:
                raise RobotError(f"movej: khop {i} = {j:.3f} ngoai gioi han [{lo}, {hi}]")
        self._check("movej", self.request("request_movej", {"time": time_s, "joint": joints14}))
        if wait:
            self.wait_joints(joints14, timeout=time_s + 5)

    def movep(self, left_pose, right_pose, time_s):
        """left_pose / right_pose = {'pos':[x,y,z], 'quat':[w,x,y,z]}"""
        for arm, p in (("left", left_pose), ("right", right_pose)):
            err = self.check_reach(arm, p["pos"])
            if err:
                raise RobotError("movep bi chan truoc khi gui: " + err)
        pos = list(left_pose["pos"]) + list(left_pose["quat"]) + list(right_pose["pos"]) + list(right_pose["quat"])
        self._check("movep", self.request("request_movep", {"time": time_s, "pos": pos}))

    def move_arm(self, arm, xyz, quat=None, speed=0.05, min_time=2.0, wait=True):
        """Dua dau tay 'left'/'right' toi (x,y,z) met. Tay kia dung yen.
        quat=None: giu nguyen huong hien tai. speed: m/s (mac dinh 5 cm/s, cham de an toan)."""
        cur = self.get_pose()
        target = {"pos": [float(v) for v in xyz], "quat": list(quat) if quat else cur[arm]["quat"]}
        dist = math.dist(cur[arm]["pos"], target["pos"])
        t = max(min_time, dist / speed)
        other = "left" if arm == "right" else "right"
        poses = {arm: target, other: cur[other]}
        self._log(f"  movep tay {arm} -> {fmt(target['pos'])}  ({dist*100:.1f} cm, {t:.1f} s)")
        self.movep(poses["left"], poses["right"], round(t, 2))
        if wait:
            time.sleep(t)                      # cho het thoi gian di chuyen cua lenh
            err = self.wait_pose(arm, target["pos"], timeout=3.0)
            self._log(f"      toi noi, sai so {err*1000:.1f} mm")
        return t

    # ------------------------------------------------------------ di chuyen muot (servo)
    def _drain(self):
        """Doc het tin nhan dang cho (khong chan). Bao loi neu robot gui notify_servo... that bai."""
        old = self.ws.gettimeout() if hasattr(self.ws, "gettimeout") else None
        try:
            if hasattr(self.ws, "settimeout"):
                self.ws.settimeout(0.0005)
            while True:
                try:
                    msg = self._recv()
                except Exception:
                    break
                t = msg.get("title", "")
                if t.startswith("notify_servo") and msg.get("data", {}).get("result") not in (None, "success"):
                    raise RobotError(f"{t}: {msg['data'].get('result')}")
        finally:
            if hasattr(self.ws, "settimeout"):
                self.ws.settimeout(old if old is not None else self.timeout)

    def servo_arm(self, arm, xyz, quat=None, speed=0.05, min_time=1.0, rate=100.0, wait=True):
        """Dua dau tay toi (x,y,z) MUOT: gui request_servop lien tuc `rate` lan/giay theo
        duong tang/giam toc em (minimum-jerk), giong cach thu vien tron2_env cua LimX dieu khien tay.
        Tay kia giu nguyen. Tra ve thoi gian di chuyen (s)."""
        cur = self.get_pose()                     # he toa do movep (dung cho cac diem da day)
        goal_move = [float(v) for v in xyz]
        other = "left" if arm == "right" else "right"
        for a, p in ((arm, goal_move), (other, cur[other]["pos"])):
            err = self.check_reach(a, p)
            if err:
                raise RobotError("servo bi chan truoc khi gui: " + err)
        # servop dung he toa do rieng (thu vien tron2_env cua LimX doc vi tri bang request_get_servo_pose).
        # Do lech giua 2 he roi bu vao, de diem day bang movep van dung duoc.
        sv = self.get_servo_pose()
        if sv is None:
            sv = cur
        delta = [s - m for s, m in zip(sv[arm]["pos"], cur[arm]["pos"])]
        if math.dist(delta, [0, 0, 0]) > 0.002:
            self._log(f"      bu lech he toa do servo: ({delta[0]*1000:+.1f}, {delta[1]*1000:+.1f}, {delta[2]*1000:+.1f}) mm")
        start = sv[arm]["pos"]
        goal = [g + d for g, d in zip(goal_move, delta)]
        q = list(quat) if quat else sv[arm]["quat"]
        dist = math.dist(start, goal)
        t_total = max(min_time, 1.875 * dist / speed)     # 1.875: toc do dinh cua minimum-jerk
        n = max(2, int(t_total * rate))
        self._log(f"  servo tay {arm} -> {fmt(goal_move)}  ({dist*100:.1f} cm, {t_total:.1f} s, {rate:.0f} Hz)")
        key_arm, key_other = f"{arm}_pos", f"{other}_pos"
        other_pose = list(sv[other]["pos"]) + list(sv[other]["quat"])
        t0 = time.perf_counter()
        for i in range(1, n + 1):
            s = i / n
            s = s * s * s * (10 - 15 * s + 6 * s * s)            # minimum-jerk 0 -> 1
            p = [a + (b - a) * s for a, b in zip(start, goal)]
            self.request("request_servop", {key_arm: p + q, key_other: other_pose}, expect_reply=False)
            if i % 10 == 0:
                self._drain()
            dt = t0 + i / rate - time.perf_counter()
            if dt > 0:
                time.sleep(dt)
        for _ in range(int(0.2 * rate)):                        # giu diem cuoi 0,2 s cho on dinh
            self.request("request_servop", {key_arm: goal + q, key_other: other_pose}, expect_reply=False)
            time.sleep(1.0 / rate)
        self._drain()
        if wait:
            err = self.wait_pose(arm, goal_move, timeout=2.0)   # kiem tra trong he toa do movep
            self._log(f"      toi noi, sai so {err*1000:.1f} mm")
        return t_total

    def get_servo_pose(self):
        """Vi tri 2 dau tay trong he toa do cua servop (lenh request_get_servo_pose, chua co trong
        tai lieu SDK, lay tu thu vien tron2_env). Tra ve None neu robot khong ho tro."""
        try:
            d = self.request("request_get_servo_pose", timeout=2.0)
        except RobotError:
            return None
        if d.get("result") != "success" or "left_position" not in d:
            return None
        return {"left": {"pos": list(d["left_position"]), "quat": list(d["left_quat"])},
                "right": {"pos": list(d["right_position"]), "quat": list(d["right_quat"])}}

    def wait_pose(self, arm, xyz, tol=0.005, timeout=3.0, max_err=0.02):
        """Cho dau tay toi gan (x,y,z). SDK khong bao khi toi noi nen phai tu kiem tra.
        Tra ve sai so (met). Sai so <= tol: dat. Het thoi gian ma sai so <= max_err: canh bao va
        tiep tuc (tay giu vi tri lech nho do trong luc). Lon hon max_err: bao loi."""
        end = time.time() + timeout
        p, err = None, None
        while True:
            p = self.get_pose()[arm]["pos"]
            err = math.dist(p, xyz)
            if err <= tol or time.time() >= end:
                break
            time.sleep(0.1)
        if err <= tol:
            return err
        if err <= max_err:
            self._log(f"      CANH BAO: tay {arm} dung lech {err*1000:.1f} mm so voi dich")
            return err
        raise RobotError(f"Tay {arm} chua toi dich: dang o {fmt(p)}, dich {fmt(xyz)}, lech {err*100:.1f} cm")

    def wait_joints(self, joints14, tol=0.02, timeout=10.0):
        end = time.time() + timeout
        q = None
        while time.time() < end:
            q = self.get_joints()[:14]
            if max(abs(a - b) for a, b in zip(q, joints14)) <= tol:
                return True
            time.sleep(0.2)
        raise RobotError(f"Tay chua ve tu the dich sau {timeout:.0f}s")

    # ------------------------------------------------------------ kep
    def gripper(self, arm, opening, speed=50, force=50, wait_s=1.0):
        """opening: 0 = dong han, 100 = mo han."""
        p = "left" if arm == "left" else "right"
        self._check("gripper", self.request("request_set_limx_2fclaw_cmd", {
            f"{p}_opening": int(opening), f"{p}_speed": int(speed), f"{p}_force": int(force)}))
        time.sleep(wait_s)


def fmt(xyz):
    return "(" + ", ".join(f"{v:.3f}" for v in xyz) + ")" if xyz else "?"
