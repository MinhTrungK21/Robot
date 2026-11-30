// Test LED chan GPIO 46 tren ESP32-S3
//
// Tu dong: LED nhay 1 giay sang / 1 giay tat, Serial Monitor in "LED SANG" / "LED TAT".
// Dieu khien tay qua Serial Monitor (115200 baud):
//   1 -> bat LED      0 -> tat LED      a -> quay lai che do tu nhay
//
// Arduino IDE: Tools > Board > ESP32S3 Dev Module
//              Tools > USB CDC On Boot > Enabled  (neu cam vao cong "USB" cua board)

const int PIN_LED = 46;
const unsigned long CHU_KY_MS = 1000;

bool tuNhay = true;
bool ledSang = false;
unsigned long lanDoiCuoi = 0;

void datLed(bool sang) {
  ledSang = sang;
  digitalWrite(PIN_LED, sang ? HIGH : LOW);
  Serial.println(sang ? "LED SANG (GPIO 46 = 3.3V)" : "LED TAT  (GPIO 46 = 0V)");
}

void setup() {
  pinMode(PIN_LED, OUTPUT);
  Serial.begin(115200);
  delay(1500);  // cho cong USB san sang
  Serial.println();
  Serial.println("=== TEST LED GPIO 46 ===");
  Serial.println("Go: 1 = bat, 0 = tat, a = tu nhay");
  datLed(false);
}

void loop() {
  if (Serial.available()) {
    char c = Serial.read();
    if (c == '1')      { tuNhay = false; datLed(true); }
    else if (c == '0') { tuNhay = false; datLed(false); }
    else if (c == 'a') { tuNhay = true;  Serial.println("Che do tu nhay"); }
  }

  if (tuNhay && millis() - lanDoiCuoi >= CHU_KY_MS) {
    lanDoiCuoi = millis();
    datLed(!ledSang);
  }
}
