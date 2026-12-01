#!/usr/bin/env python3
"""Demo: day diem A, B roi cho tay robot di  CHUAN BI -> A -> B -> CHUAN BI.

Robot phai o che do High-Level Dev (den xanh lo). Can file tron2_arm.py cung thu muc.

1) Day diem (nhich tay tung 1 cm bang lenh go):
       python3 ab_demo.py teach --arm right
   Tu the luc bat dau duoc luu lam VI TRI CHUAN BI.
   Go:  x+ x- y+ y- z+ z-   nhich 1 cm theo truc (x: ra truoc, y: sang trai, z: len tren)
        step 2              doi buoc nhich thanh 2 cm (toi da 5)
        a / b               luu vi tri hien tai lam diem A / diem B
        p                   xem vi tri hien tai
        home                ve vi tri chuan bi
        q                   luu file va thoat

2) Chay:
       python3 ab_demo.py run               # dung lai cho bam Enter truoc moi buoc
       python3 ab_demo.py run --auto        # chay lien, khong dung
       python3 ab_demo.py run --kep         # mo kep truoc A, dong kep o A, mo kep o B
       python3 ab_demo.py run --lap 3       # lap 3 lan

3) Xem cac diem da luu:
       python3 ab_demo.py show
"""

import argparse
import json
import os
import sys

from tron2_arm import Tron2, RobotError, fmt

FILE_DIEM = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diem_ab.json")
TRUC = {"x": 0, "y": 1, "z": 2}


def doc_diem():
    if not os.path.exists(FILE_DIEM):
        sys.exit(f"Chua co file {FILE_DIEM}. Chay 'python3 ab_demo.py teach' truoc.")
    with open(FILE_DIEM, encoding="utf-8") as f:
        return json.load(f)


def luu_diem(d):
    with open(FILE_DIEM, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2)
    print(f"Da luu {FILE_DIEM}")


# ------------------------------------------------------------------ TEACH
def teach(args):
    r = Tron2(args.ip)
    arm = args.arm
    home = r.get_joints()[:14]
    pose = r.get_pose()
    diem = {"arm": arm, "home_joints": home, "quat": pose[arm]["quat"], "A": None, "B": None}
    if os.path.exists(FILE_DIEM):
        cu = doc_diem()
        if cu.get("arm") == arm:
            diem["A"], diem["B"] = cu.get("A"), cu.get("B")
            print(f"Doc lai diem cu: A={fmt(diem['A'])} B={fmt(diem['B'])}")
    loi = [e for e in (Tron2.check_reach(a, pose[a]["pos"]) for a in ("left", "right")) if e]
    if loi:
        print("CANH BAO: lenh movep chi chay khi CA 2 dau tay nam trong vung voi toi (phia truoc than robot):")
        for e in loi:
            print("   - " + e)
        print("Cach dua 2 tay ra truoc ma van o High-Level Dev:")
        print("   1. Giu Grip tren tay cam VR (robot tam chuyen sang Teleop)")
        print("   2. Giu Grip trai + X va Grip phai + A -> 2 tay ve tu the khuyu 90 do, cang tay nam ngang")
        print("   3. Nha het Grip -> robot quay lai High-Level Dev, 2 tay giu nguyen o phia truoc")
        print("   4. Chay lai: python3 ab_demo.py teach")
        r.close()
        return
    print(f"VI TRI CHUAN BI (goc khop hien tai) da ghi nho. Tay dang day: {arm}")
    print(f"Dau tay {arm} dang o {fmt(pose[arm]['pos'])}")
    print("Lenh: x+ x- y+ y- z+ z- | step N | a | b | p | home | q")
    buoc = 0.01

    while True:
        try:
            lenh = input(f"teach[{arm}, buoc {buoc*100:.0f} cm]> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print()
            lenh = "q"
        try:
            if lenh in ("q", "quit", "exit"):
                luu_diem(diem)
                break
            elif len(lenh) == 2 and lenh[0] in TRUC and lenh[1] in "+-":
                p = r.get_pose()[arm]["pos"]
                p[TRUC[lenh[0]]] += buoc if lenh[1] == "+" else -buoc
                r.move_arm(arm, p, quat=diem["quat"], min_time=1.0)
                print(f"  -> dang o {fmt(r.get_pose()[arm]['pos'])}")
            elif lenh.startswith("step"):
                cm = float(lenh.split()[1])
                buoc = min(max(cm, 0.2), 5.0) / 100
            elif lenh in ("a", "b"):
                p = r.get_pose()[arm]["pos"]
                diem[lenh.upper()] = p
                print(f"  Luu diem {lenh.upper()} = {fmt(p)}")
            elif lenh == "p":
                print(f"  Tay {arm}: {fmt(r.get_pose()[arm]['pos'])}")
            elif lenh == "home":
                print("  Ve vi tri chuan bi (5 s)...")
                r.movej(home, time_s=5)
            elif lenh:
                print("  Lenh khong hop le. Dung: x+ x- y+ y- z+ z- | step N | a | b | p | home | q")
        except RobotError as e:
            print(f"  LOI: {e}")
    r.close()


# ------------------------------------------------------------------ RUN
def run(args):
    d = doc_diem()
    if not d.get("A") or not d.get("B"):
        sys.exit("Chua day du diem A va B. Chay lai 'teach'.")
    arm, quat, home = d["arm"], d["quat"], d["home_joints"]
    r = Tron2(args.ip)

    def buoc(ten):
        if not args.auto:
            input(f"\n[Enter] de {ten}  (Ctrl+C de dung) ")
        else:
            print(f"\n>> {ten}")

    def toi(ten, xyz):
        buoc(f"dua tay {arm} toi {ten} {fmt(xyz)}")
        tren = list(xyz)
        tren[2] += args.cao                      # tiep can tu phia tren
        r.move_arm(arm, tren, quat=quat, speed=args.toc_do)
        r.move_arm(arm, xyz, quat=quat, speed=args.toc_do / 2)

    def len_cao(xyz):
        tren = list(xyz)
        tren[2] += args.cao
        r.move_arm(arm, tren, quat=quat, speed=args.toc_do / 2)

    try:
        for lan in range(args.lap):
            print(f"\n===== Lan {lan + 1}/{args.lap} =====")
            buoc("ve VI TRI CHUAN BI")
            r.movej(home, time_s=5)
            if args.kep:
                r.gripper(arm, 100)
            toi("diem A", d["A"])
            if args.kep:
                print("  Dong kep")
                r.gripper(arm, 0, speed=30, force=args.luc)
            len_cao(d["A"])
            toi("diem B", d["B"])
            if args.kep:
                print("  Mo kep")
                r.gripper(arm, 100)
            len_cao(d["B"])
            buoc("ve VI TRI CHUAN BI")
            r.movej(home, time_s=5)
        print("\nXONG.")
    except KeyboardInterrupt:
        print("\nDa dung theo yeu cau. Tay robot dung tai cho.")
    except RobotError as e:
        print(f"\nLOI: {e}\nDa dung. Kiem tra robot truoc khi chay lai.")
    finally:
        r.close()


def show(args):
    d = doc_diem()
    print(f"Tay: {d['arm']}")
    print(f"Diem A: {fmt(d.get('A'))}")
    print(f"Diem B: {fmt(d.get('B'))}")
    print("Vi tri chuan bi (goc khop): " + ", ".join(f"{j:.3f}" for j in d["home_joints"]))


def main():
    p = argparse.ArgumentParser(description="Day diem A, B va chay CHUAN BI -> A -> B -> CHUAN BI")
    p.add_argument("--ip", default="10.192.1.2")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("teach", help="day diem A, B")
    t.add_argument("--arm", choices=["left", "right"], default="right")
    ru = sub.add_parser("run", help="chay CHUAN BI -> A -> B -> CHUAN BI")
    ru.add_argument("--auto", action="store_true", help="khong dung cho Enter")
    ru.add_argument("--kep", action="store_true", help="dong kep o A, mo kep o B")
    ru.add_argument("--luc", type=int, default=40, help="luc kep 0-100 (mac dinh 40)")
    ru.add_argument("--lap", type=int, default=1, help="so lan lap")
    ru.add_argument("--cao", type=float, default=0.05, help="do cao tiep can phia tren diem, met (mac dinh 0.05)")
    ru.add_argument("--toc-do", type=float, default=0.05, help="toc do dau tay m/s (mac dinh 0.05)")
    sub.add_parser("show", help="xem cac diem da luu")
    args = p.parse_args()
    {"teach": teach, "run": run, "show": show}[args.cmd](args)


if __name__ == "__main__":
    main()
