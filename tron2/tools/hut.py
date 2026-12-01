#!/usr/bin/env python3
"""Dieu khien dau hut chan khong (khi nen) cho TRON 2.

Phan cung: Arduino (code trong hut_arduino/hut_arduino.ino) cam USB vao may 10.192.1.4,
Arduino dong/ngat relay cap 24 V cho van dien tu.

Cai dat tren 10.192.1.4:
    pip3 install --user pyserial        (hoac: sudo apt install python3-serial)
    sudo usermod -aG dialout $USER      (roi dang xuat, dang nhap lai - de duoc dung cong USB)

Lenh tay (thu nghiem), mac dinh tay phai:
    python3 hut.py on                   # tay phai hut
    python3 hut.py on --side left       # tay trai hut
    python3 hut.py off --side both      # ca 2 tay nha (+ thoi nha neu co van thoi)
    python3 hut.py state --side both    # doc cong tac chan khong 2 tay
    python3 hut.py --dry-run on         # khong can Arduino, chi in ra
    python3 hut.py --host 10.192.1.60 on   # qua day LAN (module W5500) thay cho USB

Cau noi tay cam VR -> dau hut (che do Teleop):
    source /opt/ros/foxy/setup.bash
    python3 hut.py bridge                         # ca 2 tay: boc co trai/phai = hut trai/phai
    python3 hut.py bridge --side right            # chi tay phai
    python3 hut.py watch --side left              # chi xem gia tri co, de chon nguong
"""

import argparse
import sys
import time

DEFAULT_PORT = "/dev/ttyUSB0"
SIDE_CODE = {"right": "R", "left": "L"}
SIDE_VN = {"right": "PHAI", "left": "TRAI"}


def sides_of(side):
    return ["left", "right"] if side == "both" else [side]


# ---------------------------------------------------------------- dau ra (Arduino)
class Valve:
    """Gui lenh toi Arduino/ESP32: H/N/? + R (phai) hoac L (trai).

    Ket noi qua USB (port) hoac qua LAN (host, TCP cong 5005) neu co module W5500.
    """

    def __init__(self, port, baud, dry_run=False, host=None, tcp_port=5005):
        self.dry_run = dry_run
        self.ser = None
        self.host = host
        self.tcp_port = tcp_port
        self.sock = None
        self.sock_file = None
        if dry_run:
            print("[dry-run] khong mo cong USB/LAN, chi in lenh ra man hinh")
            return
        if host:
            self._connect_tcp()
            return
        try:
            import serial  # pyserial
        except ImportError:
            sys.exit("Thieu thu vien pyserial: pip3 install --user pyserial")
        try:
            self.ser = serial.Serial(port, baud, timeout=1)
        except Exception as e:
            sys.exit(f"Khong mo duoc {port}: {e}\n"
                     "  - Xem cong: ls /dev/ttyUSB* /dev/ttyACM*  (dung --port de chon)\n"
                     "  - Loi quyen: sudo usermod -aG dialout $USER roi dang nhap lai")
        time.sleep(2.0)  # Arduino tu reset khi mo cong serial
        self.ser.reset_input_buffer()

    def _connect_tcp(self):
        import socket
        self._close_tcp()
        try:
            self.sock = socket.create_connection((self.host, self.tcp_port), timeout=2.0)
        except OSError as e:
            sys.exit(f"Khong ket noi duoc {self.host}:{self.tcp_port} qua LAN: {e}\n"
                     f"  - Thu: ping {self.host}\n"
                     "  - Kiem tra cap mang W5500, IP trong code (LAN_IP), Serial Monitor go 'IP'")
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock_file = self.sock.makefile("rb")

    def _close_tcp(self):
        for f in (self.sock_file, self.sock):
            try:
                if f:
                    f.close()
            except OSError:
                pass
        self.sock = self.sock_file = None

    def _send(self, cmd):
        if self.dry_run:
            print(f"[dry-run] gui '{cmd}'")
            return "OK"
        if self.host:
            for lan in range(2):  # mat ket noi -> ket noi lai 1 lan roi gui lai
                try:
                    self.sock.sendall(cmd.encode() + b"\n")
                    line = self.sock_file.readline()
                    if not line:
                        raise OSError("ESP32 dong ket noi")
                    return line.decode(errors="replace").strip()
                except OSError as e:
                    if lan == 1:
                        return f"LOI LAN: {e}"
                    print(f"[canh bao] mat ket noi LAN ({e}), ket noi lai...")
                    self._connect_tcp()
        self.ser.write(cmd.encode() + b"\n")
        return self.ser.readline().decode(errors="replace").strip()

    def on(self, side="right"):
        return self._send("H" + SIDE_CODE[side])

    def off(self, side="right"):
        return self._send("N" + SIDE_CODE[side])

    def state(self, side="right"):
        """Tra ve True/False neu doc duoc cong tac chan khong, None neu khong ro."""
        reply = self._send("?" + SIDE_CODE[side])
        if reply.startswith("VAC 1"):
            return True
        if reply.startswith("VAC 0"):
            return False
        return None

    def close(self):
        if self.ser:
            self.ser.close()
        self._close_tcp()


# ---------------------------------------------------------------- logic nguong
class Trigger:
    """Doi gia tri co (0-100) thanh hut/nha, co vung tre de khong bat tat lien tuc.

    Mac dinh: gia tri GIAM khi boc co (kep dong) -> duoi on_below thi hut,
    tren off_above thi nha. Neu robot cua ban nguoc lai, dung --invert.
    """

    def __init__(self, on_below, off_above, invert=False):
        if on_below >= off_above:
            raise ValueError("on_below phai nho hon off_above")
        self.on_below = on_below
        self.off_above = off_above
        self.invert = invert
        self.active = None  # chua biet

    def update(self, value):
        """Tra ve True (can hut), False (can nha) khi trang thai DOI, None neu giu nguyen."""
        v = 100.0 - value if self.invert else value
        if v < self.on_below and self.active is not True:
            self.active = True
            return True
        if v > self.off_above and self.active is not False:
            self.active = False
            return False
        return None


# ---------------------------------------------------------------- ROS 2
def ros_loop(sides, on_msg, timeout_warn=1.0):
    """Goi on_msg(side, value) cho moi tay trong 'sides' moi khi co /gripper_command."""
    try:
        import rclpy
        from rclpy.node import Node
        from sensor_msgs.msg import JointState
    except ImportError:
        sys.exit("Chua nap ROS 2. Chay: source /opt/ros/foxy/setup.bash")

    names = {f"{s}_gripper": s for s in sides}

    class Listener(Node):
        def __init__(self):
            super().__init__("hut_bridge")
            self.last = time.time()
            self.warned = False
            self.create_subscription(JointState, "/gripper_command", self.cb, 10)
            self.create_timer(0.5, self.check)

        def cb(self, msg):
            self.last = time.time()
            self.warned = False
            for i, n in enumerate(msg.name):
                if n in names and i < len(msg.position):
                    on_msg(names[n], float(msg.position[i]))

        def check(self):
            if time.time() - self.last > timeout_warn and not self.warned:
                self.warned = True
                print(f"[canh bao] {timeout_warn:.0f}s khong nhan /gripper_command "
                      "(robot chua o Teleop? kinh VR chua ket noi?). Van giu nguyen trang thai.")

    rclpy.init()
    node = Listener()
    print(f"Dang nghe /gripper_command ({', '.join(names)}). Ctrl+C de dung.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


# ---------------------------------------------------------------- lenh
def cmd_manual(args):
    v = Valve(args.port, args.baud, args.dry_run, args.host, args.tcp_port)
    try:
        for side in sides_of(args.side):
            if args.cmd == "on":
                print(f"Tay {SIDE_VN[side]} hut:", v.on(side))
            elif args.cmd == "off":
                print(f"Tay {SIDE_VN[side]} nha:", v.off(side))
            else:
                s = v.state(side)
                print(f"Tay {SIDE_VN[side]}:", {True: "DA HUT CHAC (co chan khong)",
                                                 False: "KHONG co chan khong",
                                                 None: "Khong doc duoc cong tac"}[s])
    finally:
        v.close()


def cmd_bridge(args):
    v = Valve(args.port, args.baud, args.dry_run, args.host, args.tcp_port)
    sides = sides_of(args.side)
    trigs = {s: Trigger(args.on_below, args.off_above, args.invert) for s in sides}
    print(f"Tay: {', '.join(SIDE_VN[s] for s in sides)}. "
          f"Hut khi co < {args.on_below}, nha khi co > {args.off_above}"
          + (" (dao nguoc)" if args.invert else ""))

    def on_msg(side, value):
        change = trigs[side].update(value)
        if change is True:
            print(f"{SIDE_VN[side]:4s} co={value:5.1f} -> HUT  {v.on(side)}")
        elif change is False:
            print(f"{SIDE_VN[side]:4s} co={value:5.1f} -> NHA  {v.off(side)}")

    try:
        ros_loop(sides, on_msg)
    finally:
        if args.release_on_exit:
            print("Thoat: nha dau hut")
            for s in sides:
                v.off(s)
        else:
            print("Thoat: GIU NGUYEN trang thai van (dung --release-on-exit neu muon tu nha)")
        v.close()


def cmd_watch(args):
    sides = sides_of(args.side)
    stats = {s: {"now": None, "min": None, "max": None} for s in sides}

    def on_msg(side, value):
        st = stats[side]
        st["now"] = value
        st["min"] = value if st["min"] is None else min(st["min"], value)
        st["max"] = value if st["max"] is None else max(st["max"], value)
        line = "   ".join(
            f"{SIDE_VN[x]}: co={stats[x]['now']:5.1f} min={stats[x]['min']:5.1f} max={stats[x]['max']:5.1f}"
            for x in sides if stats[x]["now"] is not None)
        print("\r" + line + "   ", end="", flush=True)

    ros_loop(sides, on_msg)
    print()


def main():
    p = argparse.ArgumentParser(description="Dieu khien dau hut chan khong TRON 2")
    p.add_argument("--port", default=DEFAULT_PORT, help=f"cong USB Arduino (mac dinh {DEFAULT_PORT})")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--dry-run", action="store_true", help="khong can Arduino, chi in lenh")
    p.add_argument("--host", help="dieu khien qua LAN (W5500): IP cua ESP32/Mega, vd 10.192.1.60")
    p.add_argument("--tcp-port", type=int, default=5005, help="cong TCP (mac dinh 5005)")
    sub = p.add_subparsers(dest="cmd", required=True)

    for name, h in (("on", "hut"), ("off", "nha"), ("state", "doc cong tac chan khong")):
        sp = sub.add_parser(name, help=h)
        sp.add_argument("--side", choices=["left", "right", "both"], default="right",
                        help="tay nao (mac dinh: right)")

    b = sub.add_parser("bridge", help="tay cam VR dieu khien dau hut")
    w = sub.add_parser("watch", help="xem gia tri co de chon nguong")
    for sp in (b, w):
        sp.add_argument("--side", choices=["left", "right", "both"], default="both",
                        help="tay nao (mac dinh: both = ca 2 tay)")
    b.add_argument("--on-below", type=float, default=40.0, help="hut khi co duoi gia tri nay (mac dinh 40)")
    b.add_argument("--off-above", type=float, default=60.0, help="nha khi co tren gia tri nay (mac dinh 60)")
    b.add_argument("--invert", action="store_true", help="dao chieu neu boc co lam gia tri TANG")
    b.add_argument("--release-on-exit", action="store_true", help="tu nha khi tat chuong trinh")

    args = p.parse_args()
    if args.cmd in ("on", "off", "state"):
        cmd_manual(args)
    elif args.cmd == "bridge":
        cmd_bridge(args)
    else:
        cmd_watch(args)


if __name__ == "__main__":
    main()
