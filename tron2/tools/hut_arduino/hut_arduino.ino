// Dieu khien van dau hut chan khong cho TRON 2 - 2 TAY (trai + phai)
// Nhan lenh qua USB (115200 baud) VA qua day LAN (module W5500, TCP cong 5005) - dung song song.
// Moi lenh 1 dong:
//   H  / HR / HL  -> hut  (tay phai / phai / trai)      tra ve: OK HUT R | OK HUT L
//   N  / NR / NL  -> nha  (dong van, thoi nha BLOW_MS)  tra ve: OK NHA R | OK NHA L
//   ?  / ?R / ?L  -> doc cong tac chan khong            tra ve: VAC 1 (da hut chac) / VAC 0
//   IP            -> xem dia chi LAN                    tra ve: IP 10.192.1.60 | IP NONE
// Lenh khong ghi tay (H, N, ?) = tay PHAI -> tuong thich ban cu.
//
// Chay duoc tren: bo MCAH_PDG_V3 (ATmega2560 + W5500 tren bo), ESP32-S3 (USB + LAN W5500),
//                 ESP32 va Arduino Uno/Nano (chi USB).
// Arduino IDE: chon Board "Arduino Mega or Mega 2560" cho bo MCAH_PDG_V3.
//
// Dau noi van:                           MCAH_PDG_V3        Uno/Nano   ESP32     ESP32-S3
//   TAY PHAI  van hut                    J91 (Q1 = D6)        D7      GPIO 26   GPIO 40
//             van thoi                   J92 (Q2 = D7)        D8      GPIO 27   GPIO 41
//             cong tac chan khong        S1  (A6)             D2      GPIO 25   GPIO 6
//   TAY TRAI  van hut                    J93 (Q3 = D8)        D9      GPIO 32   GPIO 38
//             van thoi                   J94 (Q4 = D9)        D10     GPIO 33   GPIO 39
//             cong tac chan khong        S2  (A7)             D3      GPIO 14   GPIO 5
//   LED bao (sang khi co tay dang hut)   LED1 (D2)            D13     GPIO 2    GPIO 46
//
// BO MCAH_PDG_V3 (theo schematic MCAH_PDG_V3, 18/11/2021):
//   - 4 ngo ra J91..J94: PC817 + MOSFET IRF3205 dong phia am (low-side), cau chi 2A.
//     Chan 2 = +12V (qua cau chi), chan 1 = cuc D cua MOSFET -> VAN PHAI LA LOAI 12V DC,
//     noi 2 day van vao chan 1 va chan 2. Da co diode chong nguoc tren bo.
//     Kich muc THAP: chan Q = LOW -> MOSFET dan -> van chay (RELAY_ACTIVE_LOW = true).
//   - Dong tai do qua dien tro 51R + diode tai A2..A5 (IA1..IA4): lenh "A" de xem.
//   - W5500 co san tren bo: CS = D53, SCK/MOSI/MISO = D52/D51/D50, RSTn noi chung reset MCU, INTn bo trong.
//   - The SD dung chung SPI, CS = D10 -> code giu D10 o muc CAO.
//   - USB qua FT232RL -> tren Linux la /dev/ttyUSB0. Nguon vao DC 12V.
//   - Cac ngo vao S1..S10 (A6..A15) co dien tro keo len 5V san.
//
// Dau noi module LAN W5500 (ESP32-S3):
//   W5500  SCK  -> GPIO 12        W5500  CS (SCS) -> GPIO 10
//   W5500  MOSI -> GPIO 11        W5500  INT      -> GPIO 9
//   W5500  MISO -> GPIO 13        W5500  RST      -> GPIO 14
//   W5500  3.3V -> 3V3 (hoac 5V neu module co mach ha ap)   W5500 GND -> GND
//   Cam cap mang tu W5500 vao cong LAN cua robot.
// Chua cam W5500? Code van chay qua USB binh thuong.
//
// Cong tac chan khong: 1 dau vao chan tren, dau kia noi GND.
// Van 24 V la cuon cam: dung module relay co diode, hoac MOSFET + diode bao ve.
// ESP32-S3: KHONG co GPIO 22-25; GPIO 26-32 noi flash/PSRAM -> KHONG dung.
//           Tranh GPIO 0, 3, 45, 46 (strapping) cho relay; GPIO 19, 20 la USB.

// ======================= CAI DAT MANG (sua o day) =======================
// Dia chi IP rieng cho ESP32 trong mang robot 10.192.1.x.
// TRUOC KHI DUNG: tu may robot chay "ping 10.192.1.60" -> KHONG duoc co tra loi (IP con trong).
#define LAN_IP       10, 192, 1, 60
#define LAN_GATEWAY  10, 192, 1, 1
#define LAN_MASK     255, 255, 255, 0
const uint16_t LAN_PORT = 5005;
// ========================================================================

#if defined(CONFIG_IDF_TARGET_ESP32S3)
#define USE_W5500 1      // ESP32-S3: thu vien ETH cua ESP32
#define USE_ETH_AVR 0
#elif defined(ARDUINO_AVR_MEGA2560)
#define USE_W5500 0
#define USE_ETH_AVR 1    // Mega 2560: thu vien Ethernet chuan cua Arduino
#else
#define USE_W5500 0
#define USE_ETH_AVR 0
#endif

#if USE_ETH_AVR
#include <SPI.h>
#include <Ethernet.h>
const int ETH_CS = 53;   // MCAH_PDG_V3: CS_W5500 = D53 (RSTn cua W5500 noi chung reset MCU)
const int SD_CS  = 10;   // the SD dung chung SPI -> giu muc CAO de khong tranh bus
byte macAddr[] = { 0x02, 0xA1, 0x7A, 0x00, 0x00, 0x60 };   // MAC tu dat (bit "local"), doi neu co nhieu board
EthernetServer server(LAN_PORT);
EthernetClient client;
String clientBuf;
bool ethUp = false;
#endif

#if USE_W5500
#include <ETH.h>
#include <SPI.h>
const int ETH_SCK = 12, ETH_MISO = 13, ETH_MOSI = 11, ETH_CS = 10, ETH_INT = 9, ETH_RST = 14;
NetworkServer server(LAN_PORT);
NetworkClient client;
String clientBuf;
bool ethUp = false;
#endif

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
const bool LED_ACTIVE_LOW = false;
#elif defined(ARDUINO_AVR_MEGA2560)
// Bo MCAH_PDG_V3: Q1..Q4 = D6..D9 (ngo ra J91..J94), S1/S2 = A6/A7.
// 3 den bao (lay dien 5V, sang khi chan LOW -> nhin duoc ca khi chi cam USB):
//   LED8 (D2)  = tay PHAI dang hut     LED10 (D5) = tay TRAI dang hut     LED9 (D13) = dang thoi nha
Tay tay[2] = { {'R', 6, 7, A6, false}, {'L', 8, 9, A7, false} };
const int PIN_LED = 2;
const bool LED_ACTIVE_LOW = true;
#define MCAH_3LED 1
const int LED_R = 2, LED_BLOW = 13, LED_L = 5;
#define HAS_CURRENT_SENSE 1     // do dong tai qua A2..A5
#elif defined(ESP32)
Tay tay[2] = { {'R', 26, 27, 25, false}, {'L', 32, 33, 14, false} };
const int PIN_LED = 2;
const bool LED_ACTIVE_LOW = false;
#else
Tay tay[2] = { {'R', 7, 8, 2, false}, {'L', 9, 10, 3, false} };
const int PIN_LED = 13;
const bool LED_ACTIVE_LOW = false;
#endif

#ifndef HAS_CURRENT_SENSE
#define HAS_CURRENT_SENSE 0
#endif

const bool RELAY_ACTIVE_LOW = true;   // relay/opto kich muc THAP (dung cho MCAH_PDG_V3); doi false neu nguoc
const bool HAS_BLOW_VALVE   = true;   // false neu khong lap van thoi nha
const unsigned long BLOW_MS = 300;    // thoi gian thoi nha (ms)

// An toan: neu khong nhan lenh qua lau thi van GIU NGUYEN (khong tu nha de khong roi vat).
// Doi thanh so ms (vd 5000) neu muon tu nha khi mat lenh.
const unsigned long WATCHDOG_MS = 0;
unsigned long lastCmd = 0;

void relay(int pin, bool on) {
  digitalWrite(pin, (on ^ RELAY_ACTIVE_LOW) ? HIGH : LOW);
}

#ifndef MCAH_3LED
#define MCAH_3LED 0
#endif

void ledPin(int pin, bool on) {
  if (pin >= 0) digitalWrite(pin, (on ^ LED_ACTIVE_LOW) ? HIGH : LOW);
}

void led(bool on) {
  ledPin(PIN_LED, on);
}

void capNhatLed() {
#if MCAH_3LED
  ledPin(LED_R, tay[0].vacOn);    // LED8: tay phai hut
  ledPin(LED_L, tay[1].vacOn);    // LED10: tay trai hut
#else
  led(tay[0].vacOn || tay[1].vacOn);
#endif
}

void baoThoi() {                  // bao dang thoi nha trong BLOW_MS
#if MCAH_3LED
  ledPin(LED_BLOW, true);  delay(BLOW_MS);  ledPin(LED_BLOW, false);   // LED9
#else
  for (int i = 0; i < 3; i++) { led(true); delay(BLOW_MS / 6); led(false); delay(BLOW_MS / 6); }
#endif
}

String hut(Tay& t) {
  relay(t.pinBlow, false);
  relay(t.pinVac, true);
  t.vacOn = true;
  capNhatLed();
  return String("OK HUT ") + t.ten;
}

String nha(Tay& t) {
  relay(t.pinVac, false);
  t.vacOn = false;
  if (HAS_BLOW_VALVE) {
    relay(t.pinBlow, true);
    baoThoi();
    relay(t.pinBlow, false);
  }
  capNhatLed();
  return String("OK NHA ") + t.ten;
}

String diaChiIP() {
#if USE_W5500
  if (ethUp) return String("IP ") + ETH.localIP().toString();
#elif USE_ETH_AVR
  if (ethUp) {
    IPAddress ip = Ethernet.localIP();
    return String("IP ") + ip[0] + "." + ip[1] + "." + ip[2] + "." + ip[3];
  }
#endif
  return "IP NONE";
}

// Xu ly 1 dong lenh, tra ve cau tra loi (dung chung cho USB va LAN)
String xuLyLenh(String s) {
  s.trim();
  s.toUpperCase();
  if (s.length() == 0) return "";
  lastCmd = millis();
  if (s == "IP") return diaChiIP();
#if HAS_CURRENT_SENSE
  if (s == "A") {
    // Dien ap tren dien tro do dong 51R (co diode song song): ~0 V = van khong chay / dut day,
    // ~0,6-0,9 V = van dang co dong chay qua. J91..J94 = A2..A5.
    String r = "ADC";
    for (int i = 0; i < 4; i++) {
      int mv = (long)analogRead(A2 + i) * 5000L / 1023L;
      r += String(" J9") + (i + 1) + "=" + mv + "mV";
    }
    return r;
  }
#endif
  char lenh = s.charAt(0);
  char ben = s.length() > 1 ? s.charAt(1) : 'R';
  Tay* t = (ben == 'L') ? &tay[1] : (ben == 'R') ? &tay[0] : nullptr;
  if (t == nullptr) return "ERR";
  if (lenh == 'H') return hut(*t);
  if (lenh == 'N') return nha(*t);
  if (lenh == '?') return digitalRead(t->pinSw) == LOW ? "VAC 1" : "VAC 0";
  return "ERR";
}

#if USE_W5500
void suKienMang(arduino_event_id_t event) {
  switch (event) {
    case ARDUINO_EVENT_ETH_CONNECTED:    Serial.println("LAN: da cam day mang"); break;
    case ARDUINO_EVENT_ETH_GOT_IP:       ethUp = true;  Serial.println(diaChiIP() + "  cong " + LAN_PORT); break;
    case ARDUINO_EVENT_ETH_DISCONNECTED: ethUp = false; Serial.println("LAN: mat ket noi day mang"); break;
    default: break;
  }
}

void khoiDongLAN() {
  Network.onEvent(suKienMang);
  if (!ETH.begin(ETH_PHY_W5500, 1, ETH_CS, ETH_INT, ETH_RST, SPI2_HOST, ETH_SCK, ETH_MISO, ETH_MOSI)) {
    Serial.println("LAN: KHONG tim thay W5500 (kiem tra day SPI). Van dung USB binh thuong.");
    return;
  }
  ETH.config(IPAddress(LAN_IP), IPAddress(LAN_GATEWAY), IPAddress(LAN_MASK));
  server.begin();
  server.setNoDelay(true);
  Serial.println("LAN: W5500 OK, dang cho cap mang...");
}

void xuLyLAN() {
  NetworkClient moi = server.accept();
  if (moi) {
    if (client && client.connected()) client.stop();   // chi giu 1 ket noi moi nhat
    client = moi;
    client.setNoDelay(true);
    clientBuf = "";
  }
  if (!client || !client.connected()) return;
  while (client.available()) {
    char c = client.read();
    if (c == '\n') {
      String tl = xuLyLenh(clientBuf);
      clientBuf = "";
      if (tl.length()) client.println(tl);
    } else if (clientBuf.length() < 32) {
      clientBuf += c;
    }
  }
}
#endif

#if USE_ETH_AVR
void khoiDongLAN() {
  pinMode(SD_CS, OUTPUT);              // bo chon the SD de khong tranh bus SPI voi W5500
  digitalWrite(SD_CS, HIGH);
  delay(200);                          // W5500 reset chung voi MCU -> cho on dinh
  Ethernet.init(ETH_CS);               // D53 = SS: thu vien tu dat OUTPUT -> Mega la SPI master
  Ethernet.begin(macAddr, IPAddress(LAN_IP), IPAddress(LAN_GATEWAY), IPAddress(LAN_GATEWAY), IPAddress(LAN_MASK));
  if (Ethernet.hardwareStatus() == EthernetNoHardware) {
    Serial.println("LAN: KHONG tim thay W5500 (kiem tra day SPI, nguon). Van dung USB binh thuong.");
    return;
  }
  if (Ethernet.hardwareStatus() != EthernetW5500) {
    Serial.println("LAN: chip mang khong phai W5500, van thu tiep.");
  }
  server.begin();
  ethUp = true;
  Serial.println("LAN: W5500 OK  " + diaChiIP() + "  cong " + LAN_PORT);
  if (Ethernet.linkStatus() == LinkOFF) Serial.println("LAN: CHUA cam cap mang (hoac cap hong).");
}

void xuLyLAN() {
  if (!ethUp) return;
  EthernetClient moi = server.accept();
  if (moi) {
    if (client && client.connected()) client.stop();   // chi giu 1 ket noi moi nhat
    client = moi;
    clientBuf = "";
  }
  if (!client || !client.connected()) return;
  while (client.available()) {
    char c = client.read();
    if (c == '\n') {
      String tl = xuLyLenh(clientBuf);
      clientBuf = "";
      if (tl.length()) client.println(tl);
    } else if (clientBuf.length() < 32) {
      clientBuf += c;
    }
  }
}
#endif

void setup() {
  for (int i = 0; i < 2; i++) {
    // Ghi muc "tat" TRUOC khi bat OUTPUT -> van khong bi bat thoang qua luc khoi dong
    relay(tay[i].pinVac, false);
    relay(tay[i].pinBlow, false);
    pinMode(tay[i].pinVac, OUTPUT);
    pinMode(tay[i].pinBlow, OUTPUT);
    relay(tay[i].pinVac, false);
    relay(tay[i].pinBlow, false);
    pinMode(tay[i].pinSw, INPUT_PULLUP);
  }
#if MCAH_3LED
  const int dens[3] = { LED_R, LED_BLOW, LED_L };
  for (int i = 0; i < 3; i++) { ledPin(dens[i], false); pinMode(dens[i], OUTPUT); ledPin(dens[i], false); }
#else
  if (PIN_LED >= 0) pinMode(PIN_LED, OUTPUT);
  led(false);
#endif
  Serial.begin(115200);
  Serial.setTimeout(50);
  delay(500);
  // Thay dong nay trong Serial Monitor = code dang chay va Serial da thong qua cong USB.
  // ESP32-S3: neu KHONG thay -> Tools > USB CDC On Boot > Enabled roi nap lai.
  Serial.println("HUT 2 TAY san sang. Lenh: H/N/? (tay phai), HL/NL/?L (tay trai), IP");
#if USE_W5500 || USE_ETH_AVR
  khoiDongLAN();
#endif
}

void loop() {
  if (Serial.available()) {
    String tl = xuLyLenh(Serial.readStringUntil('\n'));
    if (tl.length()) Serial.println(tl);
  }

#if USE_W5500 || USE_ETH_AVR
  xuLyLAN();
#endif

  if (WATCHDOG_MS > 0 && millis() - lastCmd > WATCHDOG_MS) {
    for (int i = 0; i < 2; i++) {
      if (tay[i].vacOn) { relay(tay[i].pinVac, false); tay[i].vacOn = false; }
    }
    capNhatLed();
  }
}
