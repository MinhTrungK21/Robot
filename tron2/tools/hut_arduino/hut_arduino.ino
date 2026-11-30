// Dieu khien van dau hut chan khong cho TRON 2
// Nhan lenh qua USB (115200 baud), moi lenh 1 ky tu + xuong dong:
//   H  -> hut (mo van chan khong)            tra ve: OK HUT
//   N  -> nha (dong van, thoi nha BLOW_MS)   tra ve: OK NHA
//   ?  -> doc cong tac chan khong            tra ve: VAC 1 (da hut chac) / VAC 0
//
// Chay duoc tren Arduino Uno/Nano va ESP32 (Arduino IDE tu chon chan theo board).
//
// Dau noi:                         Arduino Uno/Nano    ESP32      ESP32-S3
//   PIN_VAC  -> IN relay 1 (van hut)      D7            GPIO 26    GPIO 40
//   PIN_BLOW -> IN relay 2 (van thoi)     D8            GPIO 27    GPIO 41
//   PIN_SW   -> cong tac chan khong       D2            GPIO 25    GPIO 6   (dau kia cua cong tac noi GND)
//   PIN_LED  -> den bao tren board        D13           GPIO 2     GPIO 46
// Van 24 V la cuon cam: dung module relay co diode, hoac MOSFET + diode bao ve.
//
// ESP32 / ESP32-S3 dung muc logic 3,3 V: chon module relay kich duoc bang 3,3 V
// (loai co opto + jumper JD-VCC, hoac module MOSFET logic-level). Relay 5V thuong co the khong an.
// ESP32:    tranh GPIO 0, 2, 5, 12, 15 (strapping) va 34-39 (chi vao).
// ESP32-S3: KHONG co GPIO 22-25; GPIO 26-32 noi flash/PSRAM -> KHONG dung.
//           Tranh GPIO 0, 3, 45, 46 (strapping) cho relay; GPIO 19, 20 la USB.
//           GPIO 40, 41 la chan JTAG (MTDO/MTDI): dung lam GPIO binh thuong khi khong go loi bang JTAG ngoai.

#if defined(CONFIG_IDF_TARGET_ESP32S3)
const int PIN_VAC  = 40;
const int PIN_BLOW = 41;
const int PIN_SW   = 6;
#elif defined(ESP32)
const int PIN_VAC  = 26;
const int PIN_BLOW = 27;
const int PIN_SW   = 25;
#else
const int PIN_VAC  = 7;
const int PIN_BLOW = 8;
const int PIN_SW   = 2;
#endif

const bool RELAY_ACTIVE_LOW = true;   // da so module relay 5V kich muc THAP; doi thanh false neu nguoc
const bool HAS_BLOW_VALVE   = true;   // false neu khong lap van thoi nha
const unsigned long BLOW_MS = 300;    // thoi gian thoi nha (ms)

// An toan: neu may tinh mat ket noi qua lau thi van GIU NGUYEN (khong tu nha de khong roi vat).
// Doi thanh so ms (vd 5000) neu muon tu nha khi mat lenh.
const unsigned long WATCHDOG_MS = 0;

// Den LED tren board: SANG khi dang hut, nhay khi thoi nha -> kiem tra duoc khi chua co relay.
// Dat PIN_LED = -1 de tat tinh nang nay.
// Neu LED sang NGUOC (tat khi hut, sang khi nha): doi LED_ACTIVE_LOW = true.
#if defined(CONFIG_IDF_TARGET_ESP32S3)
const int  PIN_LED = 46;   // board ESP32-S3 dang dung co LED o GPIO 46
#elif defined(ESP32)
const int  PIN_LED = 2;    // ESP32 DevKit thuong co LED o GPIO 2
#else
const int  PIN_LED = 13;   // Arduino Uno/Nano
#endif
const bool LED_ACTIVE_LOW = false;

unsigned long lastCmd = 0;
bool vacOn = false;

void relay(int pin, bool on) {
  digitalWrite(pin, (on ^ RELAY_ACTIVE_LOW) ? HIGH : LOW);
}

void led(bool on) {
  if (PIN_LED >= 0) digitalWrite(PIN_LED, (on ^ LED_ACTIVE_LOW) ? HIGH : LOW);
}

void setup() {
  pinMode(PIN_VAC, OUTPUT);
  pinMode(PIN_BLOW, OUTPUT);
  pinMode(PIN_SW, INPUT_PULLUP);
  relay(PIN_VAC, false);
  relay(PIN_BLOW, false);
  if (PIN_LED >= 0) pinMode(PIN_LED, OUTPUT);
  led(false);
  Serial.begin(115200);
  delay(500);
  // Thay dong nay trong Serial Monitor = code dang chay va Serial da thong qua cong USB.
  // ESP32-S3: neu KHONG thay -> Tools > USB CDC On Boot > Enabled roi nap lai.
  Serial.println("HUT san sang. Lenh: H = hut, N = nha, ? = trang thai");
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r' || c == ' ') return;
    lastCmd = millis();
    if (c == 'H') {
      relay(PIN_BLOW, false);
      relay(PIN_VAC, true);
      vacOn = true;
      led(true);
      Serial.println("OK HUT");
    } else if (c == 'N') {
      relay(PIN_VAC, false);
      vacOn = false;
      led(false);
      if (HAS_BLOW_VALVE) {
        relay(PIN_BLOW, true);
        for (int i = 0; i < 3; i++) { led(true); delay(BLOW_MS / 6); led(false); delay(BLOW_MS / 6); }
        relay(PIN_BLOW, false);
      }
      Serial.println("OK NHA");
    } else if (c == '?') {
      Serial.println(digitalRead(PIN_SW) == LOW ? "VAC 1" : "VAC 0");
    } else {
      Serial.println("ERR");
    }
  }

  if (WATCHDOG_MS > 0 && vacOn && millis() - lastCmd > WATCHDOG_MS) {
    relay(PIN_VAC, false);
    vacOn = false;
    led(false);
  }
}
