// Dieu khien van dau hut chan khong cho TRON 2 - 2 TAY (trai + phai)
// Nhan lenh qua USB (115200 baud), moi lenh 1 dong:
//   H  / HR / HL  -> hut  (tay phai / phai / trai)      tra ve: OK HUT R | OK HUT L
//   N  / NR / NL  -> nha  (dong van, thoi nha BLOW_MS)  tra ve: OK NHA R | OK NHA L
//   ?  / ?R / ?L  -> doc cong tac chan khong            tra ve: VAC 1 (da hut chac) / VAC 0
// Lenh khong ghi tay (H, N, ?) = tay PHAI -> tuong thich ban cu.
//
// Chay duoc tren Arduino Uno/Nano, ESP32 va ESP32-S3 (Arduino IDE tu chon chan theo board).
//
// Dau noi:                               Uno/Nano   ESP32     ESP32-S3
//   TAY PHAI  van hut   -> IN relay 1       D7      GPIO 26   GPIO 40
//             van thoi  -> IN relay 2       D8      GPIO 27   GPIO 41
//             cong tac chan khong           D2      GPIO 25   GPIO 6
//   TAY TRAI  van hut   -> IN relay 3       D9      GPIO 32   GPIO 38
//             van thoi  -> IN relay 4       D10     GPIO 33   GPIO 39
//             cong tac chan khong           D3      GPIO 14   GPIO 5
//   LED bao (sang khi co tay dang hut)      D13     GPIO 2    GPIO 46
// Cong tac chan khong: 1 dau vao chan tren, dau kia noi GND.
// Van 24 V la cuon cam: dung module relay co diode, hoac MOSFET + diode bao ve.
// Chi lap 1 tay? Cu de trong cac chan cua tay kia, khong sao.
//
// ESP32 / ESP32-S3 dung muc logic 3,3 V: chon module relay kich duoc bang 3,3 V
// (loai co opto + jumper JD-VCC, hoac module MOSFET logic-level).
// ESP32:    tranh GPIO 0, 2, 5, 12, 15 (strapping) va 34-39 (chi vao).
// ESP32-S3: KHONG co GPIO 22-25; GPIO 26-32 noi flash/PSRAM -> KHONG dung.
//           Tranh GPIO 0, 3, 45, 46 (strapping) cho relay; GPIO 19, 20 la USB.
//           GPIO 38-41 dung binh thuong (39-41 la chan JTAG, chi xung dot khi cam mach JTAG ngoai).

struct Tay {
  char ten;       // 'R' hoac 'L'
  int pinVac;
  int pinBlow;
  int pinSw;
  bool vacOn;
};

#if defined(CONFIG_IDF_TARGET_ESP32S3)
Tay tay[2] = { {'R', 40, 41, 6, false}, {'L', 38, 39, 5, false} };
const int PIN_LED = 46;
#elif defined(ESP32)
Tay tay[2] = { {'R', 26, 27, 25, false}, {'L', 32, 33, 14, false} };
const int PIN_LED = 2;
#else
Tay tay[2] = { {'R', 7, 8, 2, false}, {'L', 9, 10, 3, false} };
const int PIN_LED = 13;
#endif

const bool RELAY_ACTIVE_LOW = true;   // da so module relay kich muc THAP; doi thanh false neu nguoc
const bool HAS_BLOW_VALVE   = true;   // false neu khong lap van thoi nha
const unsigned long BLOW_MS = 300;    // thoi gian thoi nha (ms)
const bool LED_ACTIVE_LOW   = false;  // doi thanh true neu LED sang nguoc

// An toan: neu may tinh mat ket noi qua lau thi van GIU NGUYEN (khong tu nha de khong roi vat).
// Doi thanh so ms (vd 5000) neu muon tu nha khi mat lenh.
const unsigned long WATCHDOG_MS = 0;
unsigned long lastCmd = 0;

void relay(int pin, bool on) {
  digitalWrite(pin, (on ^ RELAY_ACTIVE_LOW) ? HIGH : LOW);
}

void led(bool on) {
  if (PIN_LED >= 0) digitalWrite(PIN_LED, (on ^ LED_ACTIVE_LOW) ? HIGH : LOW);
}

void capNhatLed() {
  led(tay[0].vacOn || tay[1].vacOn);
}

void hut(Tay& t) {
  relay(t.pinBlow, false);
  relay(t.pinVac, true);
  t.vacOn = true;
  capNhatLed();
  Serial.print("OK HUT "); Serial.println(t.ten);
}

void nha(Tay& t) {
  relay(t.pinVac, false);
  t.vacOn = false;
  if (HAS_BLOW_VALVE) {
    relay(t.pinBlow, true);
    for (int i = 0; i < 3; i++) { led(true); delay(BLOW_MS / 6); led(false); delay(BLOW_MS / 6); }
    relay(t.pinBlow, false);
  }
  capNhatLed();
  Serial.print("OK NHA "); Serial.println(t.ten);
}

void setup() {
  for (int i = 0; i < 2; i++) {
    pinMode(tay[i].pinVac, OUTPUT);
    pinMode(tay[i].pinBlow, OUTPUT);
    pinMode(tay[i].pinSw, INPUT_PULLUP);
    relay(tay[i].pinVac, false);
    relay(tay[i].pinBlow, false);
  }
  if (PIN_LED >= 0) pinMode(PIN_LED, OUTPUT);
  led(false);
  Serial.begin(115200);
  Serial.setTimeout(50);
  delay(500);
  // Thay dong nay trong Serial Monitor = code dang chay va Serial da thong qua cong USB.
  // ESP32-S3: neu KHONG thay -> Tools > USB CDC On Boot > Enabled roi nap lai.
  Serial.println("HUT 2 TAY san sang. Lenh: H/N/? (tay phai), HL/NL/?L (tay trai)");
}

void loop() {
  if (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    s.toUpperCase();
    if (s.length() > 0) {
      lastCmd = millis();
      char lenh = s.charAt(0);
      char ben = s.length() > 1 ? s.charAt(1) : 'R';
      Tay* t = (ben == 'L') ? &tay[1] : (ben == 'R') ? &tay[0] : nullptr;
      if (t == nullptr) {
        Serial.println("ERR");
      } else if (lenh == 'H') {
        hut(*t);
      } else if (lenh == 'N') {
        nha(*t);
      } else if (lenh == '?') {
        Serial.println(digitalRead(t->pinSw) == LOW ? "VAC 1" : "VAC 0");
      } else {
        Serial.println("ERR");
      }
    }
  }

  if (WATCHDOG_MS > 0 && millis() - lastCmd > WATCHDOG_MS) {
    for (int i = 0; i < 2; i++) {
      if (tay[i].vacOn) { relay(tay[i].pinVac, false); tay[i].vacOn = false; }
    }
    capNhatLed();
  }
}
