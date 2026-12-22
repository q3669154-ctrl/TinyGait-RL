#include <WiFi.h>
#include <Wire.h>
#include <Adafruit_PWMServoDriver.h>
#include <math.h>

// Arduino auto-generated prototypes may appear before the full Pose definition.
struct Pose;

// 從 config.example.h 複製一份 config.h，僅在本機填入 Wi-Fi 設定。
#include "config.h"

const uint16_t TCP_PORT = 8765;
const unsigned long CLIENT_IDLE_OFF_MS = 12000; // fail-safe: no commands for 12 s => OFF
WiFiServer server(TCP_PORT);
WiFiClient client;
bool tcpSession = false;
unsigned long lastClientCommandMs = 0;
String tcpBuffer;

// Replies go to the active TCP client, or to USB Serial for manual diagnostics.
Print &out() { return tcpSession ? static_cast<Print &>(client) : static_cast<Print &>(Serial); }

// 接線、邏輯脈寬與兩軸反向校正
Adafruit_PWMServoDriver pwm(0x40);
const int SDA_PIN = 8, SCL_PIN = 9;
const uint8_t UPPER_CH = 0, LOWER_CH = 1;
const int TRIG_PIN = 10, ECHO_PIN = 11;
// V5 logical range for +/-250us from HOME.
// Verify full linked motion under load before automated training.
// Original reverse mappings are preserved: Upper physical=3300-logical, Lower=3200-logical.
const int LO = 1350, HI = 1850, HOME = 1600, STEP = 50;
const bool UPPER_REVERSED = true, LOWER_REVERSED = true;
// Retain the original inversion calibration, even though exploration is narrower.
const int UPPER_PHYS_MIN = 1200, UPPER_PHYS_MAX = 2100;
const int LOWER_PHYS_MIN = 1200, LOWER_PHYS_MAX = 2000;
const unsigned long ECHO_TIMEOUT_US = 25000;
const int MOVE_STEP_US = 25, MOVE_DELAY_MS = 35, SETTLE_MS = 450;
// 只允許在 TCP 連線且停止、PWM 關閉時選擇速度。每次關閉輸出都回復原速。
int segmentMs = MOVE_DELAY_MS;
int settleMs = SETTLE_MS;
struct Pose {
  int upper;
  int lower;
};
Pose pose = {HOME, HOME};
bool outputsEnabled = false, interrupted = false;

// PWM 輸出與指令姿態
void disableOutputs() {
  segmentMs = MOVE_DELAY_MS;
  settleMs = SETTLE_MS;
  pwm.setPWM(UPPER_CH, 0, 4096);
  pwm.setPWM(LOWER_CH, 0, 4096);
  outputsEnabled = false;
}
void writePose(Pose p) {
  int u = UPPER_REVERSED ? UPPER_PHYS_MIN + UPPER_PHYS_MAX - p.upper : p.upper;
  int l = LOWER_REVERSED ? LOWER_PHYS_MIN + LOWER_PHYS_MAX - p.lower : p.lower;
  pwm.writeMicroseconds(UPPER_CH, u);
  pwm.writeMicroseconds(LOWER_CH, l);
  pose = p;
  outputsEnabled = true;
}

// 動作與等待期間的中斷檢查
bool checkStop() {
  if (interrupted)
    return true;
  if (tcpSession) {
    if (!client.connected()) {
      interrupted = true;
      disableOutputs();
      Serial.println("FAILSAFE TCP_DISCONNECTED");
      return true;
    }
    if (millis() - lastClientCommandMs > CLIENT_IDLE_OFF_MS) {
      interrupted = true;
      disableOutputs();
      client.println("ERR WATCHDOG_OFF");
      Serial.println("FAILSAFE WATCHDOG_OFF");
      return true;
    }
    // 移動中只接受 STOP 或 OFF，其他完整指令回覆 ERR BUSY。
    while (client.available()) {
      char c = (char)client.read();
      if (c == '\r')
        continue;
      if (c == '\n') {
        String s = tcpBuffer;
        tcpBuffer = "";
        s.trim();
        s.toLowerCase();
        lastClientCommandMs = millis();
        if (s == "stop" || s == "off") {
          interrupted = true;
          if (s == "off")
            disableOutputs();
          client.println(s == "off" ? "OK OFF" : "OK STOP");
          return true;
        }
        client.println("ERR BUSY");
      } else if (tcpBuffer.length() < 80)
        tcpBuffer += c;
      else {
        tcpBuffer = "";
        client.println("ERR TOO_LONG");
      }
    }
  } else if (Serial.available()) {
    String s = Serial.readStringUntil('\n');
    s.trim();
    s.toLowerCase();
    if (s == "stop" || s == "off") {
      interrupted = true;
      if (s == "off")
        disableOutputs();
      Serial.println(s == "off" ? "OK OFF" : "OK STOP");
      return true;
    }
    Serial.println("ERR BUSY");
  }
  return false;
}

bool waitSafe(unsigned long ms) {
  unsigned long start = millis();
  while (millis() - start < ms) {
    if (checkStop())
      return false;
    delay(10);
  }
  return true;
}

bool moveTimed(Pose dest, int segment, int settle);
bool moveTo(Pose dest) { return moveTimed(dest, MOVE_DELAY_MS, SETTLE_MS); }

bool moveTimed(Pose dest, int segment, int settle) {
  if (dest.upper < LO || dest.upper > HI || dest.lower < LO || dest.lower > HI)
    return false;
  Pose from = pose;
  int n =
      max(1, (max(abs(dest.upper - from.upper), abs(dest.lower - from.lower)) + MOVE_STEP_US - 1) /
                 MOVE_STEP_US);
  for (int i = 1; i <= n; i++) {
    if (checkStop())
      return false;
    Pose p = {from.upper + (dest.upper - from.upper) * i / n,
              from.lower + (dest.lower - from.lower) * i / n};
    writePose(p);
    if (!waitSafe(segment))
      return false;
  }
  return waitSafe(settle);
}

// 超音波取樣與中位數
float distanceOnce() {
  digitalWrite(TRIG_PIN, LOW);
  delayMicroseconds(3);
  digitalWrite(TRIG_PIN, HIGH);
  delayMicroseconds(10);
  digitalWrite(TRIG_PIN, LOW);
  unsigned long t = pulseIn(ECHO_PIN, HIGH, ECHO_TIMEOUT_US);
  if (!t)
    return NAN;
  float cm = t * 0.0343f / 2.0f;
  return cm >= 5.0f && cm <= 250.0f ? cm : NAN;
}

float distanceMedian() {
  float vals[5];
  int n = 0;
  for (int i = 0; i < 5; i++) {
    if (checkStop())
      return NAN;
    float d = distanceOnce();
    if (isfinite(d))
      vals[n++] = d;
    if (!waitSafe(65))
      return NAN;
  }
  if (n < 3)
    return NAN;
  for (int i = 0; i < n - 1; i++)
    for (int j = i + 1; j < n; j++)
      if (vals[j] < vals[i]) {
        float t = vals[i];
        vals[i] = vals[j];
        vals[j] = t;
      }
  return vals[n / 2];
}

void replyPose() {
  out().print("POSE ");
  out().print(pose.upper);
  out().print(' ');
  out().println(pose.lower);
}
void statusReport() {
  out().print("STATUS upper=");
  out().print(pose.upper);
  out().print(" lower=");
  out().print(pose.lower);
  out().print(" enabled=");
  out().print(outputsEnabled ? 1 : 0);
  out().print(" stopped=");
  out().println(interrupted ? 1 : 0);
}

void sampleDistances(int n) {
  if (n < 1 || n > 30) {
    out().println("ERR SAMPLE_RANGE");
    return;
  }
  float vals[30];
  int valid = 0;
  for (int i = 0; i < n; i++) {
    if (interrupted) {
      out().println("ERR INTERRUPTED");
      return;
    }
    float d = distanceMedian();
    if (interrupted)
      return;
    out().print("SAMPLE ");
    out().print(i + 1);
    out().print(' ');
    if (isfinite(d)) {
      out().println(d, 3);
      vals[valid++] = d;
    } else
      out().println("INVALID");
    if (!waitSafe(150))
      return;
  }
  if (valid == 0) {
    out().println("ERR NO_VALID_SAMPLES");
    return;
  }
  float minD = vals[0], maxD = vals[0], sum = 0;
  for (int i = 0; i < valid; i++) {
    minD = min(minD, vals[i]);
    maxD = max(maxD, vals[i]);
    sum += vals[i];
  }
  out().print("SAMPLE_SUMMARY valid=");
  out().print(valid);
  out().print(" mean=");
  out().print(sum / valid, 3);
  out().print(" min=");
  out().print(minD, 3);
  out().print(" max=");
  out().print(maxD, 3);
  out().print(" range=");
  out().println(maxD - minD, 3);
}

// 共用的 TCP 與 USB 序列指令
void command(String s) {
  s.trim();
  s.toLowerCase();
  if (s == "off") {
    interrupted = true;
    disableOutputs();
    out().println("OK OFF");
    return;
  }
  if (s == "stop") {
    interrupted = true;
    out().println("OK STOP");
    return;
  }
  if (s == "speed1" || s == "speed2") {
    if (!tcpSession || !interrupted || outputsEnabled) {
      out().println("ERR SPEED_STATE");
      return;
    }
    segmentMs = s == "speed1" ? 25 : 15;
    settleMs = s == "speed1" ? 350 : 250;
    out().print("OK EXP015 ");
    out().print(MOVE_STEP_US);
    out().print(' ');
    out().print(segmentMs);
    out().print(' ');
    out().println(settleMs);
    return;
  }
  if (s == "reset") {
    // Explicit rearm after a STOP. Does not move motors.
    interrupted = false;
    out().println("OK RESET");
    return;
  }
  if (s == "status") {
    statusReport();
    return;
  }
  if (s == "help") {
    out().println("HELP: reset, home, pose, status, distance, sample 10, upper 1600, lower 1600, "
                  "act 0..3, stop, off");
    return;
  }
  if (interrupted) {
    out().println("ERR STOPPED (send reset)");
    return;
  }
  if (s == "pose") {
    replyPose();
    return;
  }
  if (s.startsWith("sample ")) {
    String v = s.substring(7);
    v.trim();
    if (v.length() == 0) {
      out().println("ERR SAMPLE_ARG");
      return;
    }
    for (unsigned int i = 0; i < v.length(); i++)
      if (!isDigit(v[i])) {
        out().println("ERR SAMPLE_ARG");
        return;
      }
    sampleDistances(v.toInt());
    return;
  }
  if (s.startsWith("upper ") || s.startsWith("lower ")) {
    bool upper = s.startsWith("upper ");
    String v = s.substring(6);
    v.trim();
    if (v.length() != 4) {
      out().println("ERR PULSE_ARG");
      return;
    }
    for (unsigned int i = 0; i < v.length(); i++)
      if (!isDigit(v[i])) {
        out().println("ERR PULSE_ARG");
        return;
      }
    int us = v.toInt();
    if (us < LO || us > HI) {
      out().println("ERR LIMIT");
      return;
    }
    Pose dest = pose;
    if (upper)
      dest.upper = us;
    else
      dest.lower = us;
    if (moveTimed(dest, segmentMs, settleMs)) {
      out().print("OK ");
      out().println(upper ? "UPPER" : "LOWER");
    } else
      out().println("ERR MOVE");
    return;
  }
  if (s == "home") {
    if (moveTo({HOME, HOME}))
      out().println("OK HOME");
    else
      out().println("ERR HOME");
    return;
  }
  if (s == "distance") {
    float d = distanceMedian();
    if (isfinite(d)) {
      out().print("DIST ");
      out().println(d, 3);
    } else
      out().println("ERR DISTANCE");
    return;
  }
  if (s.startsWith("act ")) {
    String arg = s.substring(4);
    arg.trim();
    if (arg.length() != 1 || arg[0] < '0' || arg[0] > '3') {
      out().println("ERR ACTION");
      return;
    }
    int a = arg.toInt();
    Pose p = pose;
    if (a == 0)
      p.upper += STEP; // down
    if (a == 1)
      p.upper -= STEP; // up
    if (a == 2)
      p.lower += STEP; // out
    if (a == 3)
      p.lower -= STEP; // in
    if (p.upper < LO || p.upper > HI || p.lower < LO || p.lower > HI) {
      out().println("ERR LIMIT");
      return;
    }
    if (moveTo(p)) {
      out().print("OK ACT ");
      out().print(a);
      out().print(' ');
      out().print(pose.upper);
      out().print(' ');
      out().println(pose.lower);
    } else
      out().println("ERR MOVE");
    return;
  }
  out().println("ERR UNKNOWN");
}

// 開機初始化與 TCP 連線管理
void setup() {
  Serial.begin(115200);
  Serial.setTimeout(30);
  delay(1200);
  Wire.begin(SDA_PIN, SCL_PIN);
  Wire.beginTransmission(0x40);
  if (Wire.endTransmission() != 0) {
    out().println("ERR PCA9685_NOT_FOUND");
    while (true)
      delay(1000);
  }
  pwm.begin();
  pwm.setPWMFreq(50);
  delay(500);
  pinMode(TRIG_PIN, OUTPUT);
  pinMode(ECHO_PIN, INPUT);
  digitalWrite(TRIG_PIN, LOW);
  disableOutputs();
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  Serial.print("Connecting WiFi");
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 15000) {
    delay(250);
    Serial.print(".");
  }
  if (WiFi.status() == WL_CONNECTED) {
    server.begin();
    Serial.print("\nREADY CRAWLER_EXP015 IP=");
    Serial.print(WiFi.localIP());
    Serial.print(" PORT=");
    Serial.println(TCP_PORT);
  } else
    Serial.println("\nWIFI_FAILED; USB diagnostics available; restart to retry");
}

void loop() {
  if (tcpSession) {
    if (!client.connected()) {
      disableOutputs();
      interrupted = true;
      client.stop();
      tcpSession = false;
      tcpBuffer = "";
      Serial.println("FAILSAFE CLIENT_LOST: outputs OFF");
      return;
    }
    if (millis() - lastClientCommandMs > CLIENT_IDLE_OFF_MS) {
      disableOutputs();
      interrupted = true;
      client.println("ERR WATCHDOG_OFF");
      client.stop();
      tcpSession = false;
      tcpBuffer = "";
      Serial.println("FAILSAFE IDLE: outputs OFF");
      return;
    }
    while (client.available()) {
      char c = (char)client.read();
      if (c == '\r')
        continue;
      if (c == '\n') {
        String s = tcpBuffer;
        tcpBuffer = "";
        lastClientCommandMs = millis();
        command(s);
        return;
      }
      if (tcpBuffer.length() < 80)
        tcpBuffer += c;
      else {
        tcpBuffer = "";
        client.println("ERR TOO_LONG");
      }
    }
  } else {
    if (WiFi.status() == WL_CONNECTED) {
      WiFiClient incoming = server.available();
      if (incoming) {
        client = incoming;
        tcpSession = true;
        tcpBuffer = "";
        interrupted = true;
        disableOutputs(); // each connection must explicitly RESET
        lastClientCommandMs = millis();
        Serial.println("TCP client connected; waiting for reset");
      }
    }
    if (Serial.available()) {
      String s = Serial.readStringUntil('\n');
      command(s);
    }
  }
  delay(2);
}
