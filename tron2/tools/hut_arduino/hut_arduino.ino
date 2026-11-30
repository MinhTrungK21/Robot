// Dieu khien van dau hut chan khong cho TRON 2
// Nhan lenh qua USB (115200 baud), moi lenh 1 ky tu + xuong dong:
//   H  -> hut (mo van chan khong)            tra ve: OK HUT
//   N  -> nha (dong van, thoi nha BLOW_MS)   tra ve: OK NHA
//   ?  -> doc cong tac chan khong            tra ve: VAC 1 (da hut chac) / VAC 0
//
// Chay duoc tren Arduino Uno/Nano va ESP32 (Arduino IDE tu chon chan theo board).
//
// Dau noi:                         Arduino Uno/Nano    ESP32
//   PIN_VAC  -> IN relay 1 (van hut)      D7            GPIO 26
//   PIN_BLOW -> IN relay 2 (van thoi)     D8            GPIO 27
//   PIN_SW   -> cong tac chan khong       D2            GPIO 25   (dau kia cua cong tac noi GND)
// Van 24 V la cuon cam: dung module relay co diode, hoac MOSFET + diode bao ve.
//
// ESP32 dung muc logic 3,3 V: chon module relay kich duoc bang 3,3 V
// (loai co opto + jumper JD-VCC, hoac module MOSFET logic-level). Relay 5V thuong co the khong an.
// Tranh cac chan strapping cua ESP32 (GPIO 0, 2, 5, 12, 15) va chan chi-vao (GPIO 34-39).

#if defined(ESP32)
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
// ESP32 DevKit thuong co LED o GPIO 2. Dat -1 de tat tinh nang nay.
// Board co LED sang khi muc THAP (vd ESP32-C3 SuperMini, GPIO 8): doi LED_ACTIVE_LOW = true.
#if defined(ESP32)
const int  PIN_LED = 2;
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
