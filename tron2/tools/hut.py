#!/usr/bin/env python3
"""Dieu khien dau hut chan khong (khi nen) cho TRON 2.

Phan cung: Arduino (code trong hut_arduino/hut_arduino.ino) cam USB vao may 10.192.1.4,
Arduino dong/ngat relay cap 24 V cho van dien tu.

Cai dat tren 10.192.1.4:
    pip3 install --user pyserial        (hoac: sudo apt install python3-serial)
    sudo usermod -aG dialout $USER      (roi dang xuat, dang nhap lai - de duoc dung cong USB)

Lenh tay (thu nghiem):
    python3 hut.py on                   # hut
    python3 hut.py off                  # nha (+ thoi nha neu co van thoi)
    python3 hut.py state                # doc cong tac chan khong
    python3 hut.py --dry-run on         # khong can Arduino, chi in ra

Cau noi tay cam VR -> dau hut (che do Teleop):
    source /opt/ros/foxy/setup.bash
    python3 hut.py bridge --side right            # boc co phai = hut
    python3 hut.py bridge --side right --dry-run  # thu truoc, chua can Arduino
    python3 hut.py watch --side right             # chi xem gia tri co, de chon nguong
"""

import argparse
import sys
import time

DEFAULT_PORT = "/dev/ttyUSB0"


# ---------------------------------------------------------------- dau ra (Arduino)
class Valve:
    """Gui lenh 1 ky tu toi Arduino: H = hut, N = nha, ? = hoi trang thai."""

    def __init__(self, port, baud, dry_run=False):
        self.dry_run = dry_run
        self.ser = None
        if dry_run:
            print("[dry-run] khong mo cong USB, chi in lenh ra man hinh")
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

    def _send(self, ch):
        if self.dry_run:
            print(f"[dry-run] gui '{ch}'")
            return "OK"
        self.ser.write(ch.encode() + b"\n")
        return self.ser.readline().decode(errors="replace").strip()

    def on(self):
        return self._send("H")

    def off(self):
        return self._send("N")

    def state(self):
        """Tra ve True/False neu doc duoc cong tac chan khong, None neu khong ro."""
        reply = self._send("?")
        if reply.startswith("VAC 1"):
            return True
        if reply.startswith("VAC 0"):
            return False
        return None

    def close(self):
        if self.ser:
            self.ser.close()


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
def ros_loop(side, on_msg, timeout_warn=1.0):
    try:
        import rclpy
        from rclpy.node import Node
        from sensor_msgs.msg import JointState
    except ImportError:
        sys.exit("Chua nap ROS 2. Chay: source /opt/ros/foxy/setup.bash")

    name = f"{side}_gripper"

    class Listener(Node):
        def __init__(self):
            super().__init__("hut_bridge")
            self.last = time.time()
            self.warned = False
            self.create_subscription(JointState, "/gripper_command", self.cb, 10)
            self.create_timer(0.5, self.check)

        def cb(self, msg):
            if name not in msg.name:
                return
            self.last = time.time()
            self.warned = False
            on_msg(float(msg.position[msg.name.index(name)]))

        def check(self):
            if time.time() - self.last > timeout_warn and not self.warned:
                self.warned = True
                print(f"[canh bao] {timeout_warn:.0f}s khong nhan /gripper_command "
                      "(robot chua o Teleop? kinh VR chua ket noi?). Van giu nguyen trang thai.")

    rclpy.init()
    node = Listener()
    print(f"Dang nghe /gripper_command ({name}). Ctrl+C de dung.")
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


# ---------------------------------------------------------------- lenh
def cmd_manual(args):
    v = Valve(args.port, args.baud, args.dry_run)
    try:
        if args.cmd == "on":
            print("Hut:", v.on())
        elif args.cmd == "off":
            print("Nha:", v.off())
        else:
            s = v.state()
            print({True: "DA HUT CHAC (co chan khong)", False: "KHONG co chan khong",
                   None: "Khong doc duoc cong tac"}[s])
    finally:
        v.close()


def cmd_bridge(args):
    v = Valve(args.port, args.baud, args.dry_run)
    trig = Trigger(args.on_below, args.off_above, args.invert)
    print(f"Hut khi co < {args.on_below}, nha khi co > {args.off_above}"
          + (" (dao nguoc)" if args.invert else ""))

    def on_msg(value):
        change = trig.update(value)
        if change is True:
            print(f"co={value:5.1f} -> HUT  {v.on()}")
        elif change is False:
            print(f"co={value:5.1f} -> NHA  {v.off()}")

    try:
        ros_loop(args.side, on_msg)
    finally:
        if args.release_on_exit:
            print("Thoat: nha dau hut")
            v.off()
        else:
            print("Thoat: GIU NGUYEN trang thai van (dung --release-on-exit neu muon tu nha)")
        v.close()


def cmd_watch(args):
    stats = {"min": None, "max": None}

    def on_msg(value):
        stats["min"] = value if stats["min"] is None else min(stats["min"], value)
        stats["max"] = value if stats["max"] is None else max(stats["max"], value)
        print(f"\rco={value:6.1f}   nho nhat={stats['min']:6.1f}   lon nhat={stats['max']:6.1f}   ",
              end="", flush=True)

    ros_loop(args.side, on_msg)
    print()


def main():
    p = argparse.ArgumentParser(description="Dieu khien dau hut chan khong TRON 2")
    p.add_argument("--port", default=DEFAULT_PORT, help=f"cong USB Arduino (mac dinh {DEFAULT_PORT})")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--dry-run", action="store_true", help="khong can Arduino, chi in lenh")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("on", help="hut")
    sub.add_parser("off", help="nha")
    sub.add_parser("state", help="doc cong tac chan khong")

    b = sub.add_parser("bridge", help="tay cam VR dieu khien dau hut")
    w = sub.add_parser("watch", help="xem gia tri co de chon nguong")
    for sp in (b, w):
        sp.add_argument("--side", choices=["left", "right"], default="right")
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
