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
        a / b               luu diem A / B (toa do + 14 goc khop), roi tu nhac len 5 cm
                            va luu them diem phia tren (A_tren / B_tren)
        p                   xem vi tri hien tai
        home                ve vi tri chuan bi
        q                   luu file va thoat

2) Chay:
       python3 ab_demo.py run               # dung lai cho bam Enter truoc moi buoc
       python3 ab_demo.py run --auto        # chay lien, khong dung
       python3 ab_demo.py run --kep         # mo kep truoc A, dong kep o A, mo kep o B
       python3 ab_demo.py run --lap 3       # lap 3 lan
       python3 ab_demo.py run --muot        # di chuyen muot (servop 100 Hz) thay cho movep
       python3 ab_demo.py run --khop        # MUOT NHAT: theo goc khop, servoj 300 Hz, lien mach
   Diem day bang ban cu (chua co goc khop): python3 ab_demo.py hoc-khop

3) Xem cac diem da luu:
       python3 ab_demo.py show
"""

import argparse
import json
import math
import os
import sys
import time

from tron2_arm import Tron2, RobotError, fmt, phan_tich_rung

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
    diem = {"arm": arm, "home_joints": home, "quat": pose[arm]["quat"], "A": None, "B": None,
            "cao": args.cao, "khop": {}}
    if cu.get("arm") == arm:
        for k in ("A", "B", "A_tren", "B_tren"):
            diem[k] = cu.get(k)
        diem["khop"] = cu.get("khop", {})
        if diem["A"] or diem["B"]:
            print(f"Doc lai diem cu: A={fmt(diem['A'])} B={fmt(diem['B'])}")
    mover = r.servo_arm if args.muot else r.move_arm
    print(f"Tay dang day: {arm}")
    print(f"Dau tay {arm} dang o {fmt(pose[arm]['pos'])}")
    print("Lenh: x+  x-  y+  y-  z+  z-  (them so cm: x+ 5)  step N  a  b  p  home  q")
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
            elif len(lenh) >= 2 and lenh[0] in TRUC and lenh[1] in "+-":
                so = lenh[2:].replace("|", " ").replace("cm", " ").strip()
                d_m = buoc
                if so:
                    try:
                        cm = float(so)
                    except ValueError:
                        print("  Sai cu phap. Vi du: x+  hoac  x+ 5  (di 5 cm)")
                        continue
                    if not 0 < cm <= 10:
                        print("  Moi lan chi di tu 0 den 10 cm.")
                        continue
                    d_m = cm / 100
                p = r.get_pose()[arm]["pos"]
                p[TRUC[lenh[0]]] += d_m if lenh[1] == "+" else -d_m
                mover(arm, p, quat=diem["quat"], min_time=1.0)
                print(f"  -> dang o {fmt(r.get_pose()[arm]['pos'])}")
            elif lenh.startswith("step"):
                cm = float(lenh.split()[1])
                buoc = min(max(cm, 0.2), 5.0) / 100
            elif lenh in ("a", "b"):
                ten = lenh.upper()
                p = r.get_pose()[arm]["pos"]
                diem[ten] = p
                diem["khop"][ten] = r.get_joints()[:14]
                diem.setdefault("pos_khop", {})[ten] = p
                print(f"  Luu diem {ten} = {fmt(p)}  (+ 14 goc khop)")
                tren = list(p)
                tren[2] += args.cao
                print(f"  Tu nhac len {args.cao*100:.0f} cm de luu diem phia tren {ten}...")
                mover(arm, tren, quat=diem["quat"])
                diem[ten + "_tren"] = r.get_pose()[arm]["pos"]
                diem["khop"][ten + "_tren"] = r.get_joints()[:14]
                print(f"  Luu diem {ten}_tren = {fmt(diem[ten + '_tren'])}  (+ 14 goc khop)")
            elif lenh == "p":
                print(f"  Tay {arm}: {fmt(r.get_pose()[arm]['pos'])}")
            elif lenh == "home":
                print("  Ve vi tri chuan bi (5 s)...")
                r.movej(home, time_s=5)
            elif lenh:
                print("  Lenh khong hop le. Dung: x+  x-  y+  y-  z+  z-  (them so cm: x+ 5)  step N  a  b  p  home  q")
        except RobotError as e:
            print(f"  LOI: {e}")
    r.close()


# ------------------------------------------------------------------ RUN
def run(args):
    d = doc_diem()
    if not d.get("A") or not d.get("B"):
        sys.exit("Chua day du diem A va B. Chay lai 'teach'.")
    arm, quat, home = d["arm"], d["quat"], d["home_joints"]
    if args.khop:
        thieu = [k for k in ("A", "A_tren", "B", "B_tren") if k not in d.get("khop", {})]
        if thieu:
            sys.exit(f"Chua co goc khop cua: {', '.join(thieu)}. Chay 'python3 ab_demo.py hoc-khop' "
                     "(hoac day lai diem bang 'teach').")
    r = Tron2(args.ip)
    if args.khop:
        try:
            run_khop(args, d, r)
        finally:
            r.close()
        return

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


def run_khop(args, d, r):
    """Chay bang goc khop (servoj 300 Hz, spline lien mach), giong chuong trinh gap keo.
    3 doan, chi DUNG HAN tai A, B (de kep/tha) va o vi tri chuan bi:
        hien tai -> chuan bi -> tren A -> A  |  A -> tren A -> tren B -> B  |  B -> tren B -> chuan bi"""
    arm, home, k = d["arm"], d["home_joints"], d["khop"]
    doan = [
        ("chuan bi -> tren A -> A", [home, k["A_tren"], k["A"]]),
        ("A -> tren A -> tren B -> B", [k["A_tren"], k["B_tren"], k["B"]]),
        ("B -> tren B -> chuan bi", [k["B_tren"], home]),
    ]
    if args.t_doan < 0.4:
        sys.exit("--t-doan toi thieu 0.4 s")
    print(f"Che do GOC KHOP: servoj {args.hz:.0f} lan/giay, toc do khop {args.toc_khop} rad/s, moi doan >= {args.t_doan} s" + (f", loc {args.loc}" if args.loc < 1 else "") + (", co bu sai so" if args.bu else ", KHONG bu sai so"))

    def buoc(ten):
        if not args.auto:
            input(f"\n[Enter] de {ten}  (Ctrl+C de dung) ")
        else:
            print(f"\n>> {ten}")

    if args.ghi:
        r.rec_start()
    try:
        for lan in range(args.lap):
            print(f"\n===== Lan {lan + 1}/{args.lap} =====")
            if args.kep:
                r.gripper(arm, 100)
            for i, (ten, pts) in enumerate(doan):
                buoc(ten)
                r._rec_seg = str(i + 1)
                r.servoj_path(pts, speed=args.toc_khop, min_seg=args.t_doan, rate=args.hz, bu=args.bu, filt=args.loc,
                               max_vel=args.van_toc, max_acc=args.gia_toc)
                if i == 0 and args.kep:
                    print("  Dong kep")
                    r.gripper(arm, 0, speed=30, force=args.luc)
                elif i == 1 and args.kep:
                    print("  Mo kep")
                    r.gripper(arm, 100)
                if i < 2:
                    ten_diem = "A" if i == 0 else "B"
                    p_now = r.get_pose()[arm]["pos"]
                    q_now = r.get_joints()[:14]
                    err = Tron2_dist(p_now, d[ten_diem])
                    dq = max(abs(a - b) for a, b in zip(q_now, d["khop"][ten_diem]))
                    msg = f"      tai {ten_diem}: lech {err*1000:.1f} mm so voi diem da day"
                    p_ghi = d.get("pos_khop", {}).get(ten_diem)
                    if p_ghi:
                        msg += f", {Tron2_dist(p_now, p_ghi)*1000:.1f} mm so voi luc ghi goc khop"
                    print(msg + f"; khop lech toi da {math.degrees(dq):.2f} do")
        print("\nXONG.")
    except KeyboardInterrupt:
        print("\nDa dung theo yeu cau. Tay robot dung o diem servoj cuoi cung.")
    except RobotError as e:
        print(f"\nLOI: {e}\nDa dung. Kiem tra robot truoc khi chay lai.")
    finally:
        if args.ghi:
            rec = r.rec_stop(args.ghi)
            print(f"\n=== PHAN TICH RUNG (da luu {len(rec)} mau vao {args.ghi}) ===")
            print("Ca luot:")
            print(phan_tich_rung(rec))
            for i, (ten, _) in enumerate(doan):
                sub = [x for x in rec if x[1] == str(i + 1)]
                if sub:
                    print(f"Doan {i + 1} ({ten}):")
                    print(phan_tich_rung(sub, top=2))


def Tron2_dist(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b)) ** 0.5


def hoc_khop(args):
    """Cho diem A, B da day bang toa do (ban cu): di qua tung diem bang movep va ghi goc khop."""
    d = doc_diem()
    if not d.get("A") or not d.get("B"):
        sys.exit("Chua co diem A, B. Chay 'teach' truoc.")
    arm, quat, cao = d["arm"], d["quat"], args.cao
    r = Tron2(args.ip)
    try:
        if ngoai_vung(r):
            ve_chuan_bi(r, d["home_joints"], hoi=True)
        d.setdefault("khop", {})
        for ten in ("A", "B"):
            p = d[ten]
            tren = [p[0], p[1], p[2] + cao]
            input(f"\n[Enter] de di toi phia tren {ten} roi ha xuong {ten} (movep, cham)  (Ctrl+C de huy) ")
            r.move_arm(arm, tren, quat=quat)
            d[ten + "_tren"] = r.get_pose()[arm]["pos"]
            d["khop"][ten + "_tren"] = r.get_joints()[:14]
            r.move_arm(arm, p, quat=quat, speed=0.025)
            d["khop"][ten] = r.get_joints()[:14]
            p_thuc = r.get_pose()[arm]["pos"]
            d.setdefault("pos_khop", {})[ten] = p_thuc
            print(f"  Da ghi goc khop tai {ten} va {ten}_tren (movep toi {ten} lech {Tron2_dist(p_thuc, p)*1000:.1f} mm)")
            r.move_arm(arm, tren, quat=quat, speed=0.025)
        d["cao"] = cao
        luu_diem(d)
        print("Xong. Gio co the chay: python3 ab_demo.py run --khop")
        input("\n[Enter] de ve tu the chuan bi ")
        r.movej(d["home_joints"], time_s=5)
    except KeyboardInterrupt:
        print("\nDa huy (chua luu).")
    except RobotError as e:
        print(f"LOI: {e}")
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


def _doc_lien_tuc(r, giay, seg, out, t0):
    """Doc goc khop lien tuc (hoi - dap) trong `giay` giay, them vao out."""
    end = time.perf_counter() + giay
    while time.perf_counter() < end:
        t = time.perf_counter() - t0
        d = r.request("request_get_joint_state")
        q = list(d.get("q", [0] * 14))[:14]
        out.append([t, seg, None, q, list(d.get("dq", [0] * 14))[:14], list(d.get("tau", [0] * 14))[:14]])
        time.sleep(0.01)


def _lam_muot(rec, nua_cua_so_s=0.25):
    """Dien 'lenh' = goc khop lam muot (Savitzky-Golay bac 2, cua so +-0,25 s) de phan tich rung khi khong
    co servoj: phan cham (chuyen dong chinh) giu lai, phan nhanh (rung > ~3 Hz) bi loai."""
    for seg in sorted(set(x[1] for x in rec)):
        idx = [i for i, x in enumerate(rec) if x[1] == seg]
        if len(idx) < 3:
            continue
        T = rec[idx[-1]][0] - rec[idx[0]][0]
        fs = (len(idx) - 1) / T if T > 0 else 50
        H = max(2, int(round(nua_cua_so_s * fs)))
        den = (2 * H - 1) * (2 * H + 1) * (2 * H + 3)
        C = [3 * (3 * H * H + 3 * H - 1 - 5 * m * m) / den for m in range(-H, H + 1)]
        for k, i in enumerate(idx):
            if H <= k < len(idx) - H:
                rec[i][2] = [sum(c * rec[idx[k + m]][3][j] for m, c in zip(range(-H, H + 1), C)) for j in range(14)]
            else:
                rec[i][2] = None
        for i in idx:
            if rec[i][2] is None:
                rec[i][2] = list(rec[i][3])
    return [tuple(x) for x in rec if x[2] is not None]


def do_rung(args):
    """Do rung KHONG dung servoj cua minh: (1) tay dung yen, (2) tay di bang movej cua robot."""
    d = doc_file_neu_co()
    if not d.get("home_joints") or not d.get("khop", {}).get("A"):
        sys.exit("Can co tu the chuan bi va goc khop diem A (chay teach truoc).")
    r = Tron2(args.ip)
    rec, t0 = [], time.perf_counter()
    try:
        input("[Enter] de dua tay ve chuan bi bang movej roi do (Ctrl+C de huy) ")
        r.movej(d["home_joints"], time_s=6)
        time.sleep(1.0)
        print(f"1) Tay DUNG YEN {args.giay:.0f} s, khong gui lenh gi...")
        _doc_lien_tuc(r, args.giay, "dung", rec, t0)
        print("2) movej (robot tu lap duong di) toi diem A trong 4 s, dong thoi do...")
        r.request("request_movej", {"time": 4.0, "joint": [float(v) for v in d["khop"]["A"]]})
        _doc_lien_tuc(r, 4.5, "movej", rec, t0)
        print("   movej ve chuan bi trong 4 s, dong thoi do...")
        r.request("request_movej", {"time": 4.0, "joint": [float(v) for v in d["home_joints"]]})
        _doc_lien_tuc(r, 4.5, "movej", rec, t0)
    except KeyboardInterrupt:
        print("\nDa huy.")
    except RobotError as e:
        print(f"LOI: {e}")
    finally:
        r.close()
    if not rec:
        return
    rec = _lam_muot(rec)
    if args.ghi:
        with open(args.ghi, "w", encoding="utf-8") as fo:
            fo.write("t,doan," + ",".join(f"{p}{i}" for p in ("q", "dq", "tau") for i in range(14)) + "\n")
            for t, seg, _c, q, dq, tau in rec:
                fo.write(f"{t:.4f},{seg}," + ",".join(f"{v:.6f}" for v in q + dq + tau) + "\n")
    for seg, ten in (("dung", "TAY DUNG YEN"), ("movej", "MOVEJ cua robot")):
        sub_ = [x for x in rec if x[1] == seg]
        if sub_:
            print(f"\n=== {ten} ===")
            print(phan_tich_rung(sub_))
    print(f"\nSo sanh voi bang cua 'run --khop --ghi': neu muc rung TUONG DUONG -> rung do robot, khong do lenh servoj.")


def main():
    p = argparse.ArgumentParser(description="Day diem A, B va chay CHUAN BI -> A -> B -> CHUAN BI")
    p.add_argument("--ip", default="10.192.1.2")
    p.add_argument("--file", help="file luu diem (mac dinh diem_ab.json). Vd: --file diem_trai.json de day tay trai "
                                  "rieng, khong ghi de diem tay phai")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("teach", help="day diem A, B")
    t.add_argument("--muot", action="store_true", help="nhich tay muot bang servop")
    t.add_argument("--cao", type=float, default=0.05, help="khi luu A/B: tu nhac len bao nhieu met de luu diem phia tren (mac dinh 0.05)")
    t.add_argument("--arm", choices=["left", "right"], default="right")
    ru = sub.add_parser("run", help="chay CHUAN BI -> A -> B -> CHUAN BI")
    ru.add_argument("--auto", action="store_true", help="khong dung cho Enter")
    ru.add_argument("--khop", action="store_true", help="chay theo GOC KHOP: servoj 300 Hz, spline lien mach (muot nhat, giong gap keo)")
    ru.add_argument("--toc-khop", type=float, default=0.5, help="toc do khop trung binh rad/s cho --khop (mac dinh 0.5)")
    ru.add_argument("--ghi", metavar="FILE.csv", help="--khop: ghi goc khop THAT ~60 lan/s ra CSV va phan tich khop nao rung")
    ru.add_argument("--loc", type=float, default=1.0, help="--khop: filter_ratio cua servoj 0.05..1 (1 = khong loc; thu 0.5, 0.3 neu rung)")
    ru.add_argument("--van-toc", type=float, default=1.2, help="--khop: van toc khop toi da rad/s (mac dinh 1.2)")
    ru.add_argument("--gia-toc", type=float, default=3.0, help="--khop: gia toc khop toi da rad/s2 (mac dinh 3.0; giam de bot rung)")
    ru.add_argument("--t-doan", type=float, default=1.2, help="--khop: thoi gian toi thieu giua 2 diem, giay (mac dinh 1.2, nho nhat 0.4)")
    ru.add_argument("--khong-bu", dest="bu", action="store_false", help="--khop: TAT bu sai so khop o diem dung (mac dinh co bu)")
    ru.add_argument("--hz", type=float, default=300.0, help="so lenh servoj moi giay cho --khop (mac dinh 300 giong LimX)")
    ru.add_argument("--muot", action="store_true", help="di chuyen muot: servop 100 Hz, tang/giam toc em (giong chuong trinh gap keo)")
    ru.add_argument("--kep", action="store_true", help="dong kep o A, mo kep o B")
    ru.add_argument("--luc", type=int, default=40, help="luc kep 0-100 (mac dinh 40)")
    ru.add_argument("--lap", type=int, default=1, help="so lan lap")
    ru.add_argument("--cao", type=float, default=0.05, help="do cao tiep can phia tren diem, met (mac dinh 0.05)")
    ru.add_argument("--toc-do", type=float, default=0.05, help="toc do dau tay m/s (mac dinh 0.05)")
    sub.add_parser("show", help="xem cac diem da luu")
    hk = sub.add_parser("hoc-khop", help="ghi goc khop cho diem A, B da day (ban cu chi co toa do)")
    hk.add_argument("--cao", type=float, default=0.05, help="do cao diem phia tren, met (mac dinh 0.05)")
    sub.add_parser("luu-chuan-bi", help="luu goc khop hien tai lam tu the chuan bi (2 tay o phia truoc)")
    cb = sub.add_parser("chuan-bi", help="movej dua 2 tay ve tu the chuan bi da luu")
    cb.add_argument("--auto", action="store_true", help="khong hoi Enter")
    cb.add_argument("--time", type=float, default=6.0, help="thoi gian di chuyen, giay (mac dinh 6)")
    dr = sub.add_parser("do-rung", help="do rung khi tay dung yen va khi di bang movej (khong dung servoj)")
    dr.add_argument("--giay", type=float, default=5.0, help="thoi gian do luc dung yen (mac dinh 5 s)")
    dr.add_argument("--ghi", metavar="FILE.csv", help="luu so lieu ra CSV")
    args = p.parse_args()
    if args.file:
        global FILE_DIEM
        mac_dinh = FILE_DIEM
        FILE_DIEM = os.path.abspath(args.file)
        if not os.path.exists(FILE_DIEM) and os.path.exists(mac_dinh):
            with open(mac_dinh, encoding="utf-8") as fi:
                goc = json.load(fi)
            if goc.get("home_joints"):                       # dung chung tu the chuan bi
                with open(FILE_DIEM, "w", encoding="utf-8") as fo:
                    json.dump({"home_joints": goc["home_joints"]}, fo, indent=2)
                print(f"Tao {FILE_DIEM} (lay tu the chuan bi tu {os.path.basename(mac_dinh)})")
        print(f"File diem: {FILE_DIEM}")
    {"teach": teach, "run": run, "show": show, "hoc-khop": hoc_khop,
     "luu-chuan-bi": luu_chuan_bi, "chuan-bi": chuan_bi, "do-rung": do_rung}[args.cmd](args)


if __name__ == "__main__":
    main()
