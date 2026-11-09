#include "position_encoder.h"
#include "valve_actuator.h"

const unsigned long REPORT_INTERVAL_MS = 100;
const unsigned long MIN_BLOCKED_US = 300;
const byte LINE_CAPACITY = 72;
const char HELLO_LINE[] = "HELLO needle-valve-instrument 3";

volatile unsigned long paddlePulses = 0;
volatile unsigned long referencePulses = 0;
volatile unsigned long blockedSinceUs = 0;

int paddlePin = -1;
int referencePin = -1;
int beamChannel = 0;
int thresholdChannel = 1;
bool configured = false;

NoValve noValve;
StepDirValve stepDirValve;
FourPhaseValve fourPhaseValve;
ValveActuator* valve = &noValve;

NoEncoder noEncoder;
QuadratureEncoder quadratureEncoder;
SingleChannelEncoder singleChannelEncoder;
PositionEncoder* encoder = &noEncoder;

char line[LINE_CAPACITY];
byte lineLength = 0;
unsigned long lastReportMs = 0;

void onPaddleChange() {
  unsigned long now = micros();
  if (digitalRead(paddlePin) == LOW) {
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

void releaseInterrupts() {
  if (paddlePin >= 0) {
    detachInterrupt(digitalPinToInterrupt(paddlePin));
  }
  if (referencePin >= 0) {
    detachInterrupt(digitalPinToInterrupt(referencePin));
  }
}

ValveActuator* actuatorFor(int kind) {
  if (kind == 1) {
    return &stepDirValve;
  }
  if (kind == 2) {
    return &fourPhaseValve;
  }
  return &noValve;
}

PositionEncoder* encoderFor(int kind) {
  if (kind == 1) {
    return &quadratureEncoder;
  }
  if (kind == 2) {
    return &singleChannelEncoder;
  }
  return &noEncoder;
}

void configureSensors(int paddle, int reference, int beam, int threshold) {
  releaseInterrupts();
  paddlePin = paddle;
  referencePin = reference;
  beamChannel = beam;
  thresholdChannel = threshold;
  pinMode(paddlePin, INPUT_PULLUP);
  pinMode(referencePin, INPUT_PULLUP);
  attachInterrupt(digitalPinToInterrupt(paddlePin), onPaddleChange, CHANGE);
  attachInterrupt(digitalPinToInterrupt(referencePin), onReferencePulse, FALLING);
  resetCounters();
}

void configureValve(int kind, const int* pins, unsigned long intervalUs) {
  valve = actuatorFor(kind);
  valve->configure(pins, intervalUs);
}

void configureEncoder(int kind, int pinA, int pinB) {
  encoder = encoderFor(kind);
  encoder->configure(pinA, pinB);
}

bool handleConfiguration() {
  int paddle, reference, beam, threshold, kind, encoderKind, encoderA, encoderB;
  int pins[4];
  unsigned long intervalUs;
  int fields = sscanf(line, "CFG %d %d %d %d %d %d %d %d %d %lu %d %d %d", &paddle, &reference, &beam, &threshold,
                      &kind, &pins[0], &pins[1], &pins[2], &pins[3], &intervalUs, &encoderKind, &encoderA, &encoderB);
  if (fields != 13) {
    return false;
  }
  configureSensors(paddle, reference, beam, threshold);
  configureValve(kind, pins, intervalUs);
  configureEncoder(encoderKind, encoderA, encoderB);
  configured = true;
  Serial.println(F("READY"));
  return true;
}

void handleLine() {
  long target;
  unsigned long intervalUs;
  if (strcmp(line, "WHO?") == 0) {
    Serial.println(HELLO_LINE);
  } else if (strcmp(line, "RST") == 0) {
    resetCounters();
  } else if (strcmp(line, "STP") == 0) {
    valve->stop();
  } else if (strcmp(line, "ZER") == 0) {
    valve->setZero();
    encoder->reset();
  } else if (sscanf(line, "MOV %ld", &target) == 1) {
    valve->moveTo(target);
  } else if (sscanf(line, "JOG %ld", &target) == 1) {
    valve->moveBy(target);
  } else if (sscanf(line, "SPD %lu", &intervalUs) == 1) {
    valve->setInterval(intervalUs);
  } else if (!handleConfiguration()) {
    Serial.println(F("ERR"));
  }
}

void readCommands() {
  while (Serial.available() > 0) {
    char received = Serial.read();
    if (received == '\n') {
      line[lineLength] = '\0';
      lineLength = 0;
      handleLine();
    } else if (received != '\r' && lineLength < LINE_CAPACITY - 1) {
      line[lineLength++] = received;
    }
  }
}

void report(unsigned long now) {
  noInterrupts();
  unsigned long paddle = paddlePulses;
  unsigned long reference = referencePulses;
  interrupts();
  Serial.print(F("S "));
  Serial.print(now);
  Serial.print(' ');
  Serial.print(analogRead(beamChannel));
  Serial.print(' ');
  Serial.print(analogRead(thresholdChannel));
  Serial.print(' ');
  Serial.print(paddle);
  Serial.print(' ');
  Serial.print(reference);
  Serial.print(' ');
  Serial.print(valve->position());
  Serial.print(' ');
  Serial.print(valve->state());
  Serial.print(' ');
  Serial.println(encoder->count());
}

void setup() {
  Serial.begin(115200);
  Serial.println(HELLO_LINE);
}

void loop() {
  readCommands();
  valve->update();
  encoder->update(valve->direction());
  unsigned long now = millis();
  if (configured && now - lastReportMs >= REPORT_INTERVAL_MS) {
    lastReportMs = now;
    report(now);
  }
}
