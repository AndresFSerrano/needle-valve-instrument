const byte PADDLE_PIN = 2;
const byte REFERENCE_PIN = 3;
const byte BEAM_PIN = A0;
const byte THRESHOLD_PIN = A1;
const unsigned long REPORT_INTERVAL_MS = 200;
const unsigned long MIN_BLOCKED_US = 300;

volatile unsigned long paddlePulses = 0;
volatile unsigned long referencePulses = 0;
volatile unsigned long blockedSinceUs = 0;

unsigned long lastReportMs = 0;

void onPaddleChange() {
  unsigned long now = micros();
  if (digitalRead(PADDLE_PIN) == LOW) {
    blockedSinceUs = now;
  } else if (now - blockedSinceUs >= MIN_BLOCKED_US) {
    paddlePulses++;
  }
}

void onReferencePulse() {
  referencePulses++;
}

void resetCounters() {
  noInterrupts();
  paddlePulses = 0;
  referencePulses = 0;
  interrupts();
}

void setup() {
  Serial.begin(115200);
  pinMode(PADDLE_PIN, INPUT);
  pinMode(REFERENCE_PIN, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(PADDLE_PIN), onPaddleChange, CHANGE);
  attachInterrupt(digitalPinToInterrupt(REFERENCE_PIN), onReferencePulse, FALLING);
  Serial.println(F("t_ms\tA0\tA1\tpaddle\tyf"));
}

void loop() {
  if (Serial.available() > 0 && Serial.read() == 'r') {
    resetCounters();
  }

  unsigned long now = millis();
  if (now - lastReportMs < REPORT_INTERVAL_MS) {
    return;
  }
  lastReportMs = now;

  noInterrupts();
  unsigned long paddle = paddlePulses;
  unsigned long reference = referencePulses;
  interrupts();

  Serial.print(now);
  Serial.print('\t');
  Serial.print(analogRead(BEAM_PIN));
  Serial.print('\t');
  Serial.print(analogRead(THRESHOLD_PIN));
  Serial.print('\t');
  Serial.print(paddle);
  Serial.print('\t');
  Serial.println(reference);
}
