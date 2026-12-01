// TEST LED NGO RA - bo MCAH_PDG_V3 (ATmega2560)
// Arduino IDE: Board = "Arduino Mega or Mega 2560", Serial Monitor 115200 baud, "Both NL & CR".
//
// CHI CAM USB (khong can 12V): nhin 3 den LED8 / LED9 / LED10 tren bo:
//   LED8  (D2)  = tay PHAI dang hut (J91)
//   LED10 (D5)  = tay TRAI dang hut (J93)
//   LED9  (D13) = dang thoi nha (J92 hoac J94), sang 0,3 s
// CO CAP 12V vao DC-IN (J3): them LED71..74 canh J91..J94 sang theo ngo ra that.
//
// Lenh (go vao Serial Monitor roi Enter):
//   H   -> tay PHAI hut : bat J91  -> LED8 sang   (LED71 neu co 12V)
//   N   -> tay PHAI nha : tat J91, J92 loe 0,3 s  -> LED8 tat, LED9 loe
//   HL  -> tay TRAI hut : bat J93  -> LED10 sang  (LED73 neu co 12V)
//   NL  -> tay TRAI nha : tat J93, J94 loe 0,3 s  -> LED10 tat, LED9 loe
//   (Khoi dong: LED8 -> LED9 -> LED10 nhay 2 vong = code dang chay)
//   T   -> tu dong: bat lan luot J91 -> J92 -> J93 -> J94, moi cai 1 giay
//   A   -> doc dien ap do dong tai cua J91..J94 (A2..A5)
//   S   -> xem trang thai 4 ngo ra
//   X   -> TAT HET
//
// Mach ngo ra: chan Q (D6..D9) = LOW -> PC817 dan -> MOSFET dan -> LED7x sang (va van chay neu co lap).

const int Q_PIN[4]   = { 6, 7, 8, 9 };          // Q1..Q4 -> J91..J94
const char* Q_TEN[4] = { "J91 (van hut PHAI)", "J92 (van thoi PHAI)",
                         "J93 (van hut TRAI)", "J94 (van thoi TRAI)" };
const int LED_R = 2, LED_BLOW = 13, LED_L = 5;  // LED8, LED9, LED10 in tren bo, sang khi chan LOW
const int LED_BO[3]  = { 2, 13, 5 };            // LED8, LED9, LED10 in tren bo: lay dien +5V, sang khi chan LOW
const char* LED_TEN[3] = { "LED8 (D2)", "LED9 (D13)", "LED10 (D5)" };
const unsigned long LOE_MS = 300;               // thoi gian loe van thoi

bool qOn[4] = { false, false, false, false };

void datQ(int i, bool on) {
  digitalWrite(Q_PIN[i], on ? LOW : HIGH);      // kich muc THAP
  qOn[i] = on;
  digitalWrite(LED_R,    qOn[0] ? LOW : HIGH);              // LED8  = J91 tay phai hut
  digitalWrite(LED_L,    qOn[2] ? LOW : HIGH);              // LED10 = J93 tay trai hut
  digitalWrite(LED_BLOW, (qOn[1] || qOn[3]) ? LOW : HIGH);  // LED9  = J92/J94 dang thoi
}

void inTrangThai() {
  for (int i = 0; i < 4; i++) {
    Serial.print("  ");
    Serial.print(Q_TEN[i]);
    Serial.println(qOn[i] ? " : BAT  (LED sang)" : " : tat");
  }
}

void hut(int vac, int blow, const char* tl) {
  datQ(blow, false);
  datQ(vac, true);
  Serial.println(tl);
}

void nha(int vac, int blow, const char* tl) {
  datQ(vac, false);
  datQ(blow, true);
  delay(LOE_MS);
  datQ(blow, false);
  Serial.println(tl);
}

void docDong() {
  Serial.print("ADC");
  for (int i = 0; i < 4; i++) {
    long mv = (long)analogRead(A2 + i) * 5000L / 1023L;
    Serial.print(" J9"); Serial.print(i + 1); Serial.print("=");
    Serial.print(mv); Serial.print("mV");
  }
  Serial.println();
}

void tuDong() {
  Serial.println("TU DONG: bat lan luot tung ngo ra 1 giay...");
  for (int i = 0; i < 4; i++) {
    datQ(i, true);
    const char* denBo[4] = { "LED8", "LED9", "LED10", "LED9" };
    Serial.print("  "); Serial.print(Q_TEN[i]);
    Serial.print(" BAT -> "); Serial.print(denBo[i]); Serial.println(" sang (LED7" + String(i + 1) + " neu co 12V)");
    delay(1000);
    datQ(i, false);
  }
  Serial.println("XONG. Thu tu dung: LED8 -> LED9 -> LED10 -> LED9 (co 12V: LED71 -> 72 -> 73 -> 74).");
}

void setup() {
  for (int i = 0; i < 4; i++) {
    digitalWrite(Q_PIN[i], HIGH);   // ghi "tat" truoc khi bat OUTPUT -> khong bi bat thoang qua
    pinMode(Q_PIN[i], OUTPUT);
  }
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_BO[i], HIGH);  // tat
    pinMode(LED_BO[i], OUTPUT);
  }

  Serial.begin(115200);
  Serial.setTimeout(50);
  delay(300);
  Serial.println();
  Serial.println("=== TEST LED NGO RA MCAH_PDG_V3 ===");

  // Tu kiem tra: nhay LED8 -> LED9 -> LED10 (chi can nguon 5V tu USB).
  // Thay 3 den nay nhay = code DANG CHAY dung.
  Serial.println("Tu kiem tra: LED8 -> LED9 -> LED10 nhay lan luot...");
  for (int lan = 0; lan < 2; lan++) {
    for (int i = 0; i < 3; i++) {
      digitalWrite(LED_BO[i], LOW);  delay(250);
      digitalWrite(LED_BO[i], HIGH); delay(100);
    }
  }
  Serial.println("Neu LED71..74 khong sang khi go lenh: kiem tra LED11 (den bao 12V) co sang khong.");
  Serial.println("Lenh: H, N, HL, NL, T (tu dong), A (do dong), S (trang thai), X (tat het)");
  Serial.println("Nho cap 12V vao DC-IN.");
}

void loop() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  s.toUpperCase();
  if (s.length() == 0) return;

  if      (s == "H"  || s == "HR") hut(0, 1, "OK HUT R  -> LED8 SANG (J91)");
  else if (s == "N"  || s == "NR") nha(0, 1, "OK NHA R  -> LED8 tat, LED9 loe (J92)");
  else if (s == "HL")              hut(2, 3, "OK HUT L  -> LED10 SANG (J93)");
  else if (s == "NL")              nha(2, 3, "OK NHA L  -> LED10 tat, LED9 loe (J94)");
  else if (s == "T")               tuDong();
  else if (s == "A")               docDong();
  else if (s == "S")               inTrangThai();
  else if (s == "X") {
    for (int i = 0; i < 4; i++) datQ(i, false);
    Serial.println("OK TAT HET");
  }
  else {
    Serial.print("Lenh khong hop le: "); Serial.println(s);
    Serial.println("Dung: H, N, HL, NL, T, A, S, X");
  }
}
