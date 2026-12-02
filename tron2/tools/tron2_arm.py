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
        self._rec = None            # danh sach ban ghi khi dang ghi (rec_start)
        self._rec_pending = {}
        self._rec_seg = ""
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
        elif self._rec_pending and msg.get("guid") in self._rec_pending:
            t, seg, cmd = self._rec_pending.pop(msg["guid"])
            d = msg.get("data", {})
            if self._rec is not None and "q" in d:
                self._rec.append((t, seg, cmd, list(d["q"][:14]), list(d.get("dq", [0] * 14)[:14]),
                                  list(d.get("tau", [0] * 14)[:14])))
        return msg

    # ------------------------------------------------------------ ghi chuyen dong that (do rung)
    def rec_start(self):
        """Bat dau ghi: trong servoj_path, cu 5 lenh servoj (~60 lan/s) hoi goc khop that 1 lan."""
        self._rec = []
        self._rec_pending = {}
        self._rec_t0 = time.perf_counter()

    def _rec_ask(self, cmd):
        guid = uuid.uuid4().hex
        self._rec_pending[guid] = (time.perf_counter() - self._rec_t0, self._rec_seg, list(cmd))
        self.ws.send(json.dumps({"accid": self.accid, "title": "request_get_joint_state",
                                 "timestamp": int(time.time() * 1000), "guid": guid, "data": {}}))

    def rec_stop(self, path=None):
        """Dung ghi, luu CSV (neu co path), tra ve danh sach ban ghi."""
        self._drain()
        rec, self._rec, self._rec_pending = self._rec or [], None, {}
        if path:
            with open(path, "w", encoding="utf-8") as fo:
                fo.write("t,doan," + ",".join(f"{p}{i}" for p in ("lenh", "q", "dq", "tau") for i in range(14)) + "\n")
                for t, seg, cmd, q, dq, tau in rec:
                    fo.write(f"{t:.4f},{seg}," + ",".join(f"{v:.6f}" for v in cmd + q + dq + tau) + "\n")
        return rec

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

    # ------------------------------------------------------------ quy dao theo goc khop (servoj)
    def servoj_path(self, waypoints, speed=0.5, min_seg=1.2, rate=300.0, max_vel=1.2, wait=True,
                    settle_s=1.0, settle_tol=0.0008, bu=True, bu_max=0.01, filt=1.0, max_acc=3.0):
        """Chay MUOT qua cac bo goc khop (moi bo 14 gia tri) bang request_servoj `rate` lan/giay,
        giong cach chuong trinh gap keo cua LimX dieu khien tay. Duong di la spline bac 3:
        di qua dung tung diem, toc do lien tuc (khong dung giua chung), DUNG HAN o diem dau va cuoi.
        - waypoints: danh sach bo 14 goc khop. Diem dau nen la goc khop hien tai (ham tu them neu lech).
        - speed: toc do khop trung binh mong muon (rad/s) de chia thoi gian giua cac diem.
        - max_vel (rad/s), max_acc (rad/s^2): van toc / gia toc khop toi da. Neu quy dao vuot,
          ham TU KEO DAI thoi gian cho vua (khong bao loi).
        Quy dao: duong cong di qua cac diem, chay theo luat minimum-jerk tren toan duong ->
        van toc VA gia toc deu = 0 luc xuat phat va luc dung, thay doi lien tuc o giua (khong giat).
        - settle_s, settle_tol: o diem cuoi tiep tuc gui servoj toi da settle_s giay, cho den khi
          moi khop lech <= settle_tol rad (0.0008 rad ~ 0.05 do).
        - bu (mac dinh True): trong luc cho, cong dan phan lech vao lenh (giong tich phan) de bu sai so
          tay bi trong luc keo xuong; phan bu moi khop toi da bu_max rad (0.01 rad ~ 0.57 do).
        - filt: filter_ratio cua request_servoj (0..1). 1 = khong loc; nho hon = robot tu loc
          muot lenh (bot rung do lenh gui khong deu, nhung tay tre hon mot chut).
        Tra ve tong thoi gian (s)."""
        q_now = self.get_joints()
        head = q_now[14:16] if len(q_now) >= 16 else [0.0, 0.0]
        pts = [list(map(float, q_now[:14]))]
        # neu doan truoc dung bang servoj co phan bu: xuat phat tu dich cu va GIAM DAN phan bu
        # (khong bo phan bu dot ngot -> khong giat luc bat dau doan moi)
        corr0 = [0.0] * 14
        last = getattr(self, "_servo_last", None)
        if last and max(abs(a - b) for a, b in zip(last[0], pts[0])) < 0.01:
            pts[0] = list(last[0])
            corr0 = list(last[1])
        self._servo_last = None
        for w in waypoints:
            w = [float(v) for v in w[:14]]
            if max(abs(a - b) for a, b in zip(w, pts[-1])) > 1e-4:
                pts.append(w)
        if len(pts) < 2:
            return 0.0
        for k, w in enumerate(pts):
            for i, (j, lo, hi) in enumerate(zip(w, JOINT_MIN, JOINT_MAX)):
                if not lo <= j <= hi:
                    raise RobotError(f"servoj_path: diem {k}, khop {i} = {j:.3f} ngoai gioi han [{lo}, {hi}]")
        # 1) duong cong hinh hoc: spline qua cac diem, thoi diem cac diem chia theo do lech goc
        us = [0.0]
        for a, b in zip(pts, pts[1:]):
            us.append(us[-1] + max(min_seg, max(abs(x - y) for x, y in zip(a, b)) / speed))
        U = us[-1]
        if len(pts) == 2:
            splines = [(lambda a, b: (lambda u: a + (b - a) * u / U))(p0, p1) for p0, p1 in zip(pts[0], pts[1])]
        else:
            splines = []
            for i in range(14):
                ys = [p[i] for p in pts]
                v0 = (ys[1] - ys[0]) / (us[1] - us[0])           # dau/cuoi di theo huong doan thang
                vn = (ys[-1] - ys[-2]) / (us[-1] - us[-2])
                splines.append(_clamped_spline(us, ys, v0, vn))

        # 2) chay doc duong cong theo luat minimum-jerk tren toan bo thoi gian T
        def make_pos(T):
            def pos(t):
                x = min(max(t / T, 0.0), 1.0)
                sx = x * x * x * (10 - 15 * x + 6 * x * x)
                u = U * sx
                fade = 1.0 - sx                                   # phan bu doan truoc giam dan ve 0
                return [sp(u) + c * fade for sp, c in zip(splines, corr0)]
            return pos

        # 3) kiem tra gioi han khop, van toc, gia toc; vuot thi keo dai T
        T = U
        for _lan in range(6):
            pos = make_pos(T)
            n = max(3, int(T * rate))
            dt = T / n
            prev = pos(0.0)
            vprev = [0.0] * 14
            vmax = amax = 0.0
            for i in range(1, n + 1):
                cur = pos(dt * i)
                for k, (j, lo, hi) in enumerate(zip(cur, JOINT_MIN, JOINT_MAX)):
                    if not lo - 1e-3 <= j <= hi + 1e-3:
                        raise RobotError(f"servoj_path: quy dao vuot gioi han khop {k} ({j:.3f}) -> them diem / day lai")
                v = [(c - p) / dt for c, p in zip(cur, prev)]
                vmax = max(vmax, max(abs(x) for x in v))
                amax = max(amax, max(abs(a - b) / dt for a, b in zip(v, vprev)))
                prev, vprev = cur, v
            amax = max(amax, max(abs(x) for x in vprev) / dt)   # dung han o cuoi
            k = max(vmax / max_vel, (amax / max_acc) ** 0.5)
            if k <= 1.0:
                break
            T *= k * 1.03
        else:
            raise RobotError("servoj_path: khong tim duoc thoi gian thoa gioi han van toc/gia toc")
        keo = f" (keo dai tu {U:.1f} s de khong vuot gioi han)" if T > U * 1.001 else ""
        self._log(f"  servoj {len(pts)} diem, {T:.1f} s{keo}, {rate:.0f} Hz, "
                  f"van toc khop dinh {vmax:.2f} rad/s, gia toc dinh {amax:.2f} rad/s2"
                  + (f", loc {filt}" if filt < 1.0 else ""))
        filt = float(min(max(filt, 0.05), 1.0))

        dem = [0]

        def send(q):
            self.request("request_servoj", {"q": list(q) + list(head), "filter_ratio": filt},
                         expect_reply=False)
            if self._rec is not None:
                dem[0] += 1
                if dem[0] % 5 == 0:
                    self._rec_ask(q)
                    if dem[0] % 15 == 0:
                        self._drain()

        # chay: moi lenh gui dung moc thoi gian t0 + i/rate (ngu gan het, 1 ms cuoi cho ban de dung gio)
        dt_n = 1.0 / rate
        t0 = time.perf_counter()
        t_prev = t0
        gap_max = 0.0
        tre = 0
        for i in range(1, n + 1):
            send(pos(T * i / n))
            now = time.perf_counter()
            gap = now - t_prev
            gap_max = max(gap_max, gap)
            if gap > 2.0 * dt_n:
                tre += 1
            t_prev = now
            if i % 30 == 0:
                self._drain()
            _wait_until(t0 + T * i / n)
        t_run = time.perf_counter() - t0
        hz = n / t_run if t_run > 0 else 0.0
        self._log(f"  nhip gui thuc te: {hz:.0f} lan/s (muc tieu {rate:.0f}), "
                  f"khoang cach lon nhat giua 2 lenh {gap_max*1000:.1f} ms (chuan {1000/rate:.1f} ms), "
                  f"so lan tre > {2000/rate:.1f} ms: {tre}/{n}")
        if hz < 0.9 * rate or gap_max > 5.0 / rate:
            self._log("  !! may gui khong kip nhip -> tay co the rung. Chay tren 10.192.1.4 (Linux), "
                      "tat chuong trinh nang khac, hoac giam --hz")
        last = pts[-1]
        t1 = time.perf_counter()
        for k in range(1, int(0.2 * rate) + 1):               # giu diem cuoi 0,2 s
            send(last)
            _wait_until(t1 + k * dt_n)
        # cho tay toi dich (va bu sai so neu bu=True), tiep tuc gui servoj de robot khong mat lenh
        goal = pts[-1]
        corr = [0.0] * 14
        t_s = time.perf_counter()
        err = None
        while True:
            self._drain()
            q = self.get_joints()[:14]
            diff = [g - a for g, a in zip(goal, q)]
            err = max(abs(v) for v in diff)
            if err <= settle_tol or time.perf_counter() - t_s >= settle_s:
                break
            corr_old = corr
            if bu:
                corr = [max(-bu_max, min(bu_max, c + 0.5 * d)) for c, d in zip(corr, diff)]
            m = int(0.2 * rate)                                   # 0,2 s roi do lai
            t1 = time.perf_counter()
            for k in range(1, m + 1):                             # tang phan bu theo minimum-jerk, khong nhay nac
                x = k / m
                a = x * x * x * (10 - 15 * x + 6 * x * x)
                send([g + c0 + (c1 - c0) * a for g, c0, c1 in zip(goal, corr_old, corr)])
                _wait_until(t1 + k * dt_n)
        self._servo_last = (list(goal), list(corr))
        bu_txt = f", bu toi da {math.degrees(max(abs(c) for c in corr)):.2f} do" if bu else ""
        self._log(f"  giu diem cuoi: khop lech {math.degrees(err):.2f} do sau "
                  f"{time.perf_counter() - t_s + 0.2:.1f} s{bu_txt}")
        self._drain()
        if wait:
            self.wait_joints(pts[-1], tol=0.02, timeout=2.0)
        return T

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


def phan_tich_rung(rec, top=4):
    """Tu ban ghi rec_stop(): tim khop rung. Tra ve chuoi bao cao.
    Rung = phan dao dong nhanh cua (goc that - goc lenh) sau khi tru trung binh truot ~0,15 s.
    Duoi ~0.01 do coi nhu khong rung."""
    if len(rec) < 20:
        return "  (it du lieu qua, khong phan tich duoc)"
    ts = [r[0] for r in rec]
    T = ts[-1] - ts[0]
    fs = (len(rec) - 1) / T if T > 0 else 0
    W = 4                                                    # trung binh truot 9 mau (~0,15 s)
    out = [f"  {len(rec)} mau trong {T:.1f} s (~{fs:.0f} mau/s)"]
    rows = []
    for j in range(14):
        q = [r[3][j] for r in rec]
        cmd = [r[2][j] for r in rec]
        tau = [r[5][j] for r in rec]
        res, rest = [], []
        e = [x - c for x, c in zip(q, cmd)]                  # sai lech that - lenh (duong di da bi tru)
        for i in range(W, len(q) - W):
            res.append(e[i] - sum(e[i - W:i + W + 1]) / (2 * W + 1))
            rest.append(tau[i] - sum(tau[i - W:i + W + 1]) / (2 * W + 1))
        rms = (sum(x * x for x in res) / len(res)) ** 0.5
        rmst = (sum(x * x for x in rest) / len(rest)) ** 0.5
        cross = sum(1 for a, b in zip(res, res[1:]) if a * b < 0)
        f = cross / 2 / T if T > 0 else 0
        bam = max(abs(a - b) for a, b in zip(q, cmd))
        rows.append((rms, j, f, rmst, bam))
    rows.sort(reverse=True)
    out.append("  khop      rung (do, RMS)   tan so ~Hz   rung luc (Nm, RMS)   lech lon nhat so voi lenh (do)")
    for rms, j, f, rmst, bam in rows[:top]:
        ten = f"{'trai' if j < 7 else 'phai'} {j % 7 + 1} (#{j})"
        out.append(f"  {ten:<11} {math.degrees(rms):>10.3f}      {f:>8.1f}        {rmst:>10.3f}          {math.degrees(bam):>8.2f}")
    return "\n".join(out)


def _wait_until(t_target):
    """Cho toi moc perf_counter t_target: ngu phan lon, ~1 ms cuoi cho ban de dung gio hon time.sleep."""
    while True:
        d = t_target - time.perf_counter()
        if d <= 0:
            return
        if d > 0.0015:
            time.sleep(d - 0.001)


def _clamped_spline(ts, ys, v0=0.0, vn=0.0):
    """Spline bac 3 di qua (ts[i], ys[i]), dao ham o 2 dau = v0, vn. Tra ve ham f(t)."""
    n = len(ts) - 1
    h = [ts[i + 1] - ts[i] for i in range(n)]
    # he phuong trinh 3 duong cheo cho dao ham bac 2 M[0..n] (clamped: f'(t0) = f'(tn) = 0)
    a = [0.0] * (n + 1); b = [0.0] * (n + 1); c = [0.0] * (n + 1); d = [0.0] * (n + 1)
    b[0], c[0], d[0] = 2 * h[0], h[0], 6 * ((ys[1] - ys[0]) / h[0] - v0)
    for i in range(1, n):
        a[i], b[i], c[i] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        d[i] = 6 * ((ys[i + 1] - ys[i]) / h[i] - (ys[i] - ys[i - 1]) / h[i - 1])
    a[n], b[n], d[n] = h[n - 1], 2 * h[n - 1], 6 * (vn - (ys[n] - ys[n - 1]) / h[n - 1])
    for i in range(1, n + 1):                                   # khu Thomas
        m = a[i] / b[i - 1]
        b[i] -= m * c[i - 1]
        d[i] -= m * d[i - 1]
    M = [0.0] * (n + 1)
    M[n] = d[n] / b[n]
    for i in range(n - 1, -1, -1):
        M[i] = (d[i] - c[i] * M[i + 1]) / b[i]

    def f(t):
        t = min(max(t, ts[0]), ts[-1])
        i = n - 1
        for k in range(n):
            if t <= ts[k + 1]:
                i = k
                break
        hi, x0, x1 = h[i], ts[i + 1] - t, t - ts[i]
        return (M[i] * x0 ** 3 + M[i + 1] * x1 ** 3) / (6 * hi) \
            + (ys[i] / hi - M[i] * hi / 6) * x0 + (ys[i + 1] / hi - M[i + 1] * hi / 6) * x1
    return f


def fmt(xyz):
    return "(" + ", ".join(f"{v:.3f}" for v in xyz) + ")" if xyz else "?"
