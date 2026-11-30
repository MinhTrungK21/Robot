#!/usr/bin/env python3
"""Dieu khien kep 2 ngon LimX cua TRON 2 tu terminal.

Gui lenh qua WebSocket toi main controller (mac dinh ws://10.192.1.2:5000).
Robot phai o che do High-Level Dev (den xanh lo).

Cai dat:   pip3 install websocket-client

Vi du:
    python3 kep.py open                  # mo ca 2 kep
    python3 kep.py close --side right    # dong kep phai
    python3 kep.py set 40 --side left    # kep trai mo 40%
    python3 kep.py close --force 30      # dong ca 2 kep, luc kep 30%
    python3 kep.py state                 # doc trang thai 2 kep
    python3 kep.py                       # che do go lenh tuong tac
"""

import argparse
import json
import sys
import time
import uuid

try:
    import websocket  # websocket-client
except ImportError:
    sys.exit("Thieu thu vien: chay 'pip3 install websocket-client' roi thu lai.")


class Robot:
    def __init__(self, ip, port, accid=None, timeout=5.0):
        self.timeout = timeout
        url = f"ws://{ip}:{port}"
        try:
            self.ws = websocket.create_connection(url, timeout=timeout)
        except Exception as e:
            sys.exit(f"Khong ket noi duoc {url}: {e}\n"
                     "Kiem tra: may tinh da noi Wi-Fi/day mang cua robot chua, ping duoc 10.192.1.2 chua.")
        self.accid = accid or self._wait_accid()

    def _wait_accid(self):
        """Robot gui notify_robot_info moi giay, trong do co SN (accid)."""
        end = time.time() + self.timeout
        while time.time() < end:
            msg = json.loads(self.ws.recv())
            if msg.get("title") == "notify_robot_info":
                return msg["accid"]
        sys.exit("Khong nhan duoc SN robot. Dung --accid <SN> (xem SN o http://10.192.1.2:8080).")

    def request(self, title, data):
        guid = uuid.uuid4().hex
        self.ws.send(json.dumps({
            "accid": self.accid,
            "title": title,
            "timestamp": int(time.time() * 1000),
            "guid": guid,
            "data": data,
        }))
        end = time.time() + self.timeout
        while time.time() < end:
            msg = json.loads(self.ws.recv())
            if msg.get("guid") == guid:
                return msg.get("data", {})
            if msg.get("title") == "notify_invalid_request":
                return {"result": "fail_invalid_request", "detail": msg.get("data")}
        return {"result": "timeout"}

    def close(self):
        self.ws.close()


def gripper_cmd(robot, side, opening, speed, force):
    data = {}
    for s in (["left", "right"] if side == "both" else [side]):
        data[f"{s}_opening"] = opening
        data[f"{s}_speed"] = speed
        data[f"{s}_force"] = force
    resp = robot.request("request_set_limx_2fclaw_cmd", data)
    ok = resp.get("result") == "success"
    print(("OK" if ok else "LOI") + f": {side} -> mo {opening}%  (toc do {speed}, luc {force})"
          + ("" if ok else f"  [{resp}]"))
    if not ok:
        explain(resp.get("result"))


ERRORS = {
    "fail_is_not_develop_mode": (
        "Robot chua o che do High-Level Dev.\n"
        "  Tay cam co man hinh: L1 + X (neu tay dang gio) -> L1 + [] (Idle) -> R1 + > den 'High-Level Dev' (den xanh lo).\n"
        "  Hoac web http://10.192.1.2:8080 -> Robot Control -> Idle Mode -> Developer."
    ),
    "fail_motor": "Loi motor kep. Kiem tra day cap kep, tat bat lai robot.",
    "fail_invalid_request": "Robot khong hieu lenh (sai dinh dang).",
    "timeout": "Robot khong tra loi. Kiem tra ket noi mang.",
}


def explain(code):
    print("  -> " + ERRORS.get(code, f"Ma loi '{code}'. Xem TRON 2 SDK Development Guide."))


def gripper_state(robot):
    d = robot.request("request_get_limx_2fclaw_state", {})
    if d.get("result") != "success":
        print(f"LOI: {d}")
        explain(d.get("result"))
        return
    for s in ("left", "right"):
        print(f"{s:5s}: mo {d.get(s + '_opening')}%  toc do {d.get(s + '_speed')}  luc {d.get(s + '_force')}")


def pct(v):
    v = int(v)
    if not 0 <= v <= 100:
        raise argparse.ArgumentTypeError("gia tri phai tu 0 den 100")
    return v


def run(robot, args):
    if args.cmd == "open":
        gripper_cmd(robot, args.side, 100, args.speed, args.force)
    elif args.cmd == "close":
        gripper_cmd(robot, args.side, 0, args.speed, args.force)
    elif args.cmd == "set":
        gripper_cmd(robot, args.side, args.value, args.speed, args.force)
    elif args.cmd == "state":
        gripper_state(robot)


def interactive(robot, parser):
    print(f"Da ket noi robot {robot.accid}. Go lenh, vi du:")
    print("  open | close | set 50 | open --side left | close --side right --force 30 | state | exit")
    while True:
        try:
            line = input("kep> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            continue
        if line in ("exit", "quit", "q"):
            break
        try:
            run(robot, parser.parse_args(line.split()))
        except SystemExit:
            pass  # argparse da in loi, tiep tuc


def build_parser():
    p = argparse.ArgumentParser(description="Dieu khien kep LimX cua TRON 2")
    p.add_argument("--ip", default="10.192.1.2", help="IP main controller (mac dinh 10.192.1.2)")
    p.add_argument("--port", type=int, default=5000)
    p.add_argument("--accid", help="SN robot (bo trong de tu lay)")
    sub = p.add_subparsers(dest="cmd")

    def common(sp):
        sp.add_argument("--side", choices=["left", "right", "both"], default="both", help="kep nao (mac dinh: ca 2)")
        sp.add_argument("--speed", type=pct, default=50, help="toc do 0-100 (mac dinh 50)")
        sp.add_argument("--force", type=pct, default=50, help="luc kep 0-100 (mac dinh 50)")

    common(sub.add_parser("open", help="mo hoan toan (100%%)"))
    common(sub.add_parser("close", help="dong hoan toan (0%%)"))
    sp = sub.add_parser("set", help="dat do mo 0-100%%")
    sp.add_argument("value", type=pct, help="0 = dong han, 100 = mo han")
    common(sp)
    sub.add_parser("state", help="doc trang thai 2 kep")
    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    robot = Robot(args.ip, args.port, args.accid)
    try:
        if args.cmd:
            run(robot, args)
        else:
            sub_parser = build_parser()
            interactive(robot, sub_parser)
    finally:
        robot.close()


if __name__ == "__main__":
    main()
