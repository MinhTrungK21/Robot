#!/usr/bin/env python3
"""Xem / khai bao TAI o dau tay (payload) va xem che do mem (compliance) cua TRON 2.

Dung khi thay dau tay (vd: 4 dau hut chan khong thay cho kep LimX): khai bao sai khoi luong /
trong tam -> bo dieu khien bu trong luc sai -> tay trieu xuong, de dao dong.

  python3 tai.py xem
  python3 tai.py dat --arm right --kg 0.45 --cz 0.06          # 0.45 kg, trong tam cach mat bich 6 cm
  python3 tai.py tu-do --arm right                             # robot TU DO tai (tay co the cu dong!)

Robot phai o che do High-Level Dev (den xanh lo).
"""
import argparse
import sys

from tron2_arm import Tron2, RobotError

TEN_TAY = {"left": 0, "right": 1}


def xem(r):
    d = r.request("request_get_payload_param")
    if d.get("result") != "success":
        print(f"Doc tai: {d.get('result')}")
    else:
        v = list(d.get("data", []))
        if len(v) >= 8:
            for ten, k in (("TRAI", 0), ("PHAI", 4)):
                m, mx, my, mz = v[k:k + 4]
                tt = [x / m for x in (mx, my, mz)] if m > 1e-6 else [0, 0, 0]
                print(f"Tay {ten}: m = {m:.3f} kg, mc = ({mx:.4f}, {my:.4f}, {mz:.4f}) kg.m"
                      f"  -> trong tam ({tt[0]*100:.1f}, {tt[1]*100:.1f}, {tt[2]*100:.1f}) cm")
        else:
            print(f"Tai (du lieu tho): {v}")
    try:
        c = r.request("request_get_compliant_enable")
        print(f"Che do mem (compliance): {'BAT' if c.get('enable') else 'tat'}  ({c.get('result')})")
        p = r.request("request_get_compliant_param")
        if p.get("result") == "success":
            for k in ("joint_toque", "cart_force"):
                if k in p:
                    print(f"  {k}: {p[k]}")
    except RobotError as e:
        print(f"Che do mem: khong doc duoc ({e})")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default="10.192.1.2")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("xem", help="xem tai dang khai bao 2 tay + che do mem")
    d = sub.add_parser("dat", help="khai bao tai bang tay")
    d.add_argument("--arm", choices=["left", "right"], required=True)
    d.add_argument("--kg", type=float, required=True, help="khoi luong tai (dau hut + gia + ong khi), kg")
    d.add_argument("--cx", type=float, default=0.0, help="trong tam theo x cua mat bich, m (mac dinh 0)")
    d.add_argument("--cy", type=float, default=0.0, help="trong tam theo y cua mat bich, m (mac dinh 0)")
    d.add_argument("--cz", type=float, default=0.0, help="trong tam cach mat bich theo truc tay, m")
    t = sub.add_parser("tu-do", help="robot tu do tai (request_fit_payload_param)")
    t.add_argument("--arm", choices=["left", "right"], required=True)
    a = ap.parse_args()

    r = Tron2(a.ip)
    try:
        if a.cmd == "xem":
            xem(r)
        elif a.cmd == "dat":
            if not 0 <= a.kg <= 3:
                sys.exit("Khoi luong phai trong 0..3 kg")
            data = [a.kg, a.kg * a.cx, a.kg * a.cy, a.kg * a.cz]
            print("Truoc:"); xem(r)
            input(f"\n[Enter] de khai bao tay {a.arm}: m={a.kg} kg, mc={[round(x, 4) for x in data[1:]]} kg.m (Ctrl+C huy) ")
            res = r.request("request_set_payload_param", {"arm": TEN_TAY[a.arm], "data": data})
            print(f"Ket qua: {res.get('result')}")
            print("Sau:"); xem(r)
        elif a.cmd == "tu-do":
            print("CANH BAO: robot se tu do tai cua tay", a.arm, "- tay co the tu cu dong.")
            print("Don sach vung xung quanh tay, dung xa, cam san nut dung khan cap.")
            print("Truoc:"); xem(r)
            input("\n[Enter] de bat dau (Ctrl+C huy) ")
            res = r.request("request_fit_payload_param", {"arm": TEN_TAY[a.arm]}, timeout=120)
            print(f"Ket qua: {res.get('result')}  {res.get('message', '')}")
            print("Sau:"); xem(r)
    except KeyboardInterrupt:
        print("\nDa huy.")
    except RobotError as e:
        print(f"LOI: {e}")
    finally:
        r.close()


if __name__ == "__main__":
    main()
