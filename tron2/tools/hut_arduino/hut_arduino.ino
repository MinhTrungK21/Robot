// Dieu khien van dau hut chan khong cho TRON 2 - 2 TAY (trai + phai)
// Nhan lenh qua USB (115200 baud) VA qua day LAN (module W5500, TCP cong 5005) - dung song song.
// Moi lenh 1 dong:
//   H  / HR / HL  -> hut  (tay phai / phai / trai)      tra ve: OK HUT R | OK HUT L
//   N  / NR / NL  -> nha  (dong van, thoi nha BLOW_MS)  tra ve: OK NHA R | OK NHA L
//   ?  / ?R / ?L  -> doc cong tac chan khong            tra ve: VAC 1 (da hut chac) / VAC 0
//   IP            -> xem dia chi LAN                    tra ve: IP 10.192.1.60 | IP NONE
// Lenh khong ghi tay (H, N, ?) = tay PHAI -> tuong thich ban cu.
//
// Chay duoc tren: Arduino Mega 2560 (USB + LAN W5500), ESP32-S3 (USB + LAN W5500),
//                 ESP32 va Arduino Uno/Nano (chi USB).
//
// Dau noi van:                           Mega 2560  Uno/Nano   ESP32     ESP32-S3
//   TAY PHAI  van hut   -> IN relay 1       D22       D7      GPIO 26   GPIO 40
//             van thoi  -> IN relay 2       D23       D8      GPIO 27   GPIO 41
//             cong tac chan khong           D24       D2      GPIO 25   GPIO 6
//   TAY TRAI  van hut   -> IN relay 3       D25       D9      GPIO 32   GPIO 38
//             van thoi  -> IN relay 4       D26       D10     GPIO 33   GPIO 39
//             cong tac chan khong           D27       D3      GPIO 14   GPIO 5
//   LED bao (sang khi co tay dang hut)      D13       D13     GPIO 2    GPIO 46
//
// Dau noi module LAN W5500 voi ARDUINO MEGA 2560 (dung cum chan SPI 50-53 hoac dau ICSP 6 chan):
//   W5500  MISO -> D50            W5500  CS (SCS) -> D10
//   W5500  MOSI -> D51            W5500  RST      -> D9   (hoac noi len 5V/3V3 qua dien tro)
//   W5500  SCK  -> D52            W5500  INT      -> de trong
//   W5500  GND  -> GND
//   W5500  NGUON: chan 5V cua module (neu module co mach ha ap 3,3V) -> 5V cua Mega.
//                 Module chi co chan 3.3V -> dung NGUON 3,3V RIENG (>= 200 mA).
//                 KHONG lay chan 3.3V cua Mega: chi cho ~50 mA, W5500 can ~130 mA.
//   Chan D53 phai la OUTPUT (code da dat) de Mega o che do SPI master. Khong dung D4 neu co the nho SD.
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
const int ETH_CS = 10, ETH_RST = 9;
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
#elif defined(ARDUINO_AVR_MEGA2560)
Tay tay[2] = { {'R', 22, 23, 24, false}, {'L', 25, 26, 27, false} };
const int PIN_LED = 13;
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

// An toan: neu khong nhan lenh qua lau thi van GIU NGUYEN (khong tu nha de khong roi vat).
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
    for (int i = 0; i < 3; i++) { led(true); delay(BLOW_MS / 6); led(false); delay(BLOW_MS / 6); }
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
  pinMode(53, OUTPUT);                 // giu Mega o che do SPI master
  pinMode(ETH_RST, OUTPUT);            // reset W5500
  digitalWrite(ETH_RST, LOW);  delay(10);
  digitalWrite(ETH_RST, HIGH); delay(200);
  Ethernet.init(ETH_CS);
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
