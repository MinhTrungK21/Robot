#!/usr/bin/env python3
"""Demo: day diem A, B roi cho tay robot di  CHUAN BI -> A -> B -> CHUAN BI.

Robot phai o che do High-Level Dev (den xanh lo). Can file tron2_arm.py cung thu muc.

0) Luu TU THE CHUAN BI (lam 1 lan) - vi lenh movep chi chay khi 2 tay o phia truoc than:
       Robot o Teleop, giu Grip trai + X va Grip phai + A (2 tay khuyu 90 do), nha Grip, GIU che do Teleop
       python3 ab_demo.py luu-chuan-bi
   Sau do chuyen robot sang High-Level Dev (tay ha xuong - binh thuong) va:
       python3 ab_demo.py chuan-bi          # movej dua 2 tay ra truoc

1) Day diem (nhich tay tung 1 cm bang lenh go):
       python3 ab_demo.py teach --arm right
   Neu 2 tay chua o phia truoc, chuong trinh tu movej ve tu the chuan bi (hoi Enter truoc).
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
       python3 ab_demo.py run --muot        # di chuyen muot (servop 100 Hz) thay cho movep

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
def doc_file_neu_co():
    if os.path.exists(FILE_DIEM):
        with open(FILE_DIEM, encoding="utf-8") as f:
            return json.load(f)
    return {}


def ngoai_vung(r):
    pose = r.get_pose()
    return [e for e in (Tron2.check_reach(a, pose[a]["pos"]) for a in ("left", "right")) if e]


def huong_dan_luu_chuan_bi():
    print("Can luu TU THE CHUAN BI (2 tay o phia truoc) truoc. Lam 1 lan:")
    print("   1. Chuyen robot sang Teleop, giu Grip trai + X va Grip phai + A")
    print("      -> 2 tay ve tu the khuyu 90 do, cang tay nam ngang. Nha Grip, GIU NGUYEN che do Teleop.")
    print("   2. Chay: python3 ab_demo.py luu-chuan-bi")
    print("   3. Chuyen robot sang High-Level Dev (tay se ha xuong - binh thuong).")
    print("   4. Chay: python3 ab_demo.py chuan-bi   (movej dua 2 tay ra truoc)")


def ve_chuan_bi(r, home, hoi=True, time_s=6.0):
    if hoi:
        input(f"[Enter] de movej dua 2 tay ve TU THE CHUAN BI ({time_s:.0f} s), Ctrl+C de huy ")
    r.movej(home, time_s=time_s)


def teach(args):
    r = Tron2(args.ip)
    arm = args.arm
    cu = doc_file_neu_co()
    home = cu.get("home_joints")
    if ngoai_vung(r):
        if not home:
            print("CANH BAO: lenh movep chi chay khi CA 2 dau tay nam phia truoc than robot.")
            huong_dan_luu_chuan_bi()
            r.close()
            return
        print("2 tay chua o phia truoc -> dua ve tu the chuan bi da luu.")
        ve_chuan_bi(r, home)
        loi = ngoai_vung(r)
        if loi:
            print("Tu the chuan bi da luu van co tay ngoai vung voi toi: " + "; ".join(loi))
            print("Luu lai tu the khac (dua tay ra xa than hon) bang 'luu-chuan-bi'.")
            r.close()
            return
    if not home:
        home = r.get_joints()[:14]
        print("Chua co tu the chuan bi da luu -> dung tu the hien tai.")
    pose = r.get_pose()
    diem = {"arm": arm, "home_joints": home, "quat": pose[arm]["quat"], "A": None, "B": None}
    if cu.get("arm") == arm:
        diem["A"], diem["B"] = cu.get("A"), cu.get("B")
        if diem["A"] or diem["B"]:
            print(f"Doc lai diem cu: A={fmt(diem['A'])} B={fmt(diem['B'])}")
    print(f"Tay dang day: {arm}")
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
                (r.servo_arm if args.muot else r.move_arm)(arm, p, quat=diem["quat"], min_time=1.0)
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

    mv = r.servo_arm if args.muot else r.move_arm      # --muot: servop 100 Hz, tang/giam toc em
    if args.muot:
        print("Che do MUOT: gui servop 100 lan/giay")

    def toi(ten, xyz):
        buoc(f"dua tay {arm} toi {ten} {fmt(xyz)}")
        tren = list(xyz)
        tren[2] += args.cao                      # tiep can tu phia tren
        mv(arm, tren, quat=quat, speed=args.toc_do)
        mv(arm, xyz, quat=quat, speed=args.toc_do / 2)

    def len_cao(xyz):
        tren = list(xyz)
        tren[2] += args.cao
        mv(arm, tren, quat=quat, speed=args.toc_do / 2)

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


def luu_chuan_bi(args):
    """Doc goc khop hien tai (2 tay dang o phia truoc) va luu lam tu the chuan bi."""
    r = Tron2(args.ip)
    try:
        q = r.get_joints()
    except RobotError as e:
        print(f"Khong doc duoc goc khop qua SDK: {e}")
        print("Thu doc qua ROS 2 (chi de XEM, khong tu luu vi chua chac thu tu khop):")
        print("   source /opt/ros/foxy/setup.bash && ros2 topic echo /joint_states --once")
        print("Gui ket qua cho nguoi phu trach de doi chieu thu tu khop.")
        r.close()
        return
    home = q[:14]
    pose = r.get_pose()
    print("Goc khop (rad): " + ", ".join(f"{j:.3f}" for j in home))
    for a in ("left", "right"):
        loi = Tron2.check_reach(a, pose[a]["pos"])
        print(f"Dau tay {a}: {fmt(pose[a]['pos'])}  " + ("OK" if not loi else "CANH BAO: " + loi))
    d = doc_file_neu_co()
    d["home_joints"] = home
    d.setdefault("arm", "right")
    luu_diem(d)
    print("Da luu TU THE CHUAN BI. Chuyen robot sang High-Level Dev roi chay: python3 ab_demo.py chuan-bi")
    r.close()


def chuan_bi(args):
    d = doc_file_neu_co()
    if not d.get("home_joints"):
        huong_dan_luu_chuan_bi()
        return
    r = Tron2(args.ip)
    try:
        ve_chuan_bi(r, d["home_joints"], hoi=not args.auto, time_s=args.time)
        loi = ngoai_vung(r)
        print("Da ve tu the chuan bi." + ("" if not loi else "  CANH BAO: " + "; ".join(loi)))
    except KeyboardInterrupt:
        print("\nDa huy.")
    except RobotError as e:
        print(f"LOI: {e}")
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
    t.add_argument("--muot", action="store_true", help="nhich tay muot bang servop")
    t.add_argument("--arm", choices=["left", "right"], default="right")
    ru = sub.add_parser("run", help="chay CHUAN BI -> A -> B -> CHUAN BI")
    ru.add_argument("--auto", action="store_true", help="khong dung cho Enter")
    ru.add_argument("--muot", action="store_true", help="di chuyen muot: servop 100 Hz, tang/giam toc em (giong chuong trinh gap keo)")
    ru.add_argument("--kep", action="store_true", help="dong kep o A, mo kep o B")
    ru.add_argument("--luc", type=int, default=40, help="luc kep 0-100 (mac dinh 40)")
    ru.add_argument("--lap", type=int, default=1, help="so lan lap")
    ru.add_argument("--cao", type=float, default=0.05, help="do cao tiep can phia tren diem, met (mac dinh 0.05)")
    ru.add_argument("--toc-do", type=float, default=0.05, help="toc do dau tay m/s (mac dinh 0.05)")
    sub.add_parser("show", help="xem cac diem da luu")
    sub.add_parser("luu-chuan-bi", help="luu goc khop hien tai lam tu the chuan bi (2 tay o phia truoc)")
    cb = sub.add_parser("chuan-bi", help="movej dua 2 tay ve tu the chuan bi da luu")
    cb.add_argument("--auto", action="store_true", help="khong hoi Enter")
    cb.add_argument("--time", type=float, default=6.0, help="thoi gian di chuyen, giay (mac dinh 6)")
    args = p.parse_args()
    {"teach": teach, "run": run, "show": show,
     "luu-chuan-bi": luu_chuan_bi, "chuan-bi": chuan_bi}[args.cmd](args)


if __name__ == "__main__":
    main()
