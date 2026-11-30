// TU KIEM TRA TIN HIEU RELAY tren ESP32-S3 - khong can LED, khong can dong ho
//
// Nguyen ly: chan RA (relay) noi bang 1 soi day sang chan VAO (doc).
// ESP32 tu bat/tat chan RA roi doc lai o chan VAO -> neu khop thi chan RA hoat dong dung.
//
// NOI DAY (dung day cam jumper):
//   GPIO 40 (relay van hut)  ----day---->  GPIO 7
//   GPIO 41 (relay van thoi) ----day---->  GPIO 8
//   GPIO 6 (cong tac chan khong): de trong, roi cham vao GND de thu
//
// Arduino IDE: Board = ESP32S3 Dev Module, USB CDC On Boot = Enabled
// Mo Serial Monitor 115200 baud. Go 't' de chay lai bai kiem tra.

struct Cap { int ra; int vao; const char* ten; };
Cap caps[] = {
  {40, 7, "GPIO 40 (relay van hut)  -> GPIO 7"},
  {41, 8, "GPIO 41 (relay van thoi) -> GPIO 8"},
};
const int SO_CAP = sizeof(caps) / sizeof(caps[0]);
const int PIN_SW = 6;

bool kiemTraCap(const Cap& c) {
  bool ok = true;
  for (int lan = 0; lan < 3; lan++) {
    for (int muc = 0; muc <= 1; muc++) {
      digitalWrite(c.ra, muc);
      delay(5);
      int doc = digitalRead(c.vao);
      if (doc != muc) {
        Serial.printf("   lan %d: dat %s -> doc duoc %s  SAI\n",
                      lan + 1, muc ? "3.3V" : "0V", doc ? "3.3V" : "0V");
        ok = false;
      }
    }
  }
  digitalWrite(c.ra, HIGH);  // tra ve muc nghi (relay kich muc thap -> HIGH = tat)
  return ok;
}

void chayKiemTra() {
  Serial.println();
  Serial.println("=========== KIEM TRA TIN HIEU ===========");
  int dat = 0;
  for (int i = 0; i < SO_CAP; i++) {
    bool ok = kiemTraCap(caps[i]);
    Serial.printf("%-40s : %s\n", caps[i].ten, ok ? "DAT" : "LOI (kiem tra day noi)");
    if (ok) dat++;
  }
  Serial.printf("Ket qua: %d/%d cap DAT\n", dat, SO_CAP);
  Serial.println("Cong tac chan khong (GPIO 6): cham day GPIO 6 vao GND de thu, man hinh se bao.");
  Serial.println("Go 't' de kiem tra lai.");
}

void setup() {
  for (int i = 0; i < SO_CAP; i++) {
    pinMode(caps[i].ra, OUTPUT);
    digitalWrite(caps[i].ra, HIGH);
    pinMode(caps[i].vao, INPUT_PULLDOWN);  // khong noi day -> doc 0, de phat hien day hong
  }
  pinMode(PIN_SW, INPUT_PULLUP);
  Serial.begin(115200);
  delay(1500);
  chayKiemTra();
}

int swCu = -1;

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == 't') chayKiemTra();
  }
  int sw = digitalRead(PIN_SW);
  if (sw != swCu) {
    swCu = sw;
    Serial.println(sw == LOW ? "GPIO 6 = GND  -> cong tac chan khong: DA HUT (VAC 1)"
                             : "GPIO 6 = ho   -> cong tac chan khong: CHUA HUT (VAC 0)");
  }
  delay(20);
}
