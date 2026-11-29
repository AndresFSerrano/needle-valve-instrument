#include "home_switch.h"
#include "position_encoder.h"
#include "valve_actuator.h"

const unsigned long REPORT_INTERVAL_MS = 10;
const unsigned long MIN_BLOCKED_US = 300;
const unsigned long ENCODER_GRACE_MS = 200;
const byte LINE_CAPACITY = 72;
const char HELLO_LINE[] = "HELLO needle-valve-instrument 10";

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

enum HomingState { HOMING_IDLE = 0, HOMING_SEARCHING = 1, HOMING_FOUND = 2, HOMING_FAILED = 3 };

NoHomeSwitch noHomeSwitch;
LimitSwitch limitSwitch;
HomeSwitch* homeSwitch = &noHomeSwitch;
int closingDirection = -1;
HomingState homing = HOMING_IDLE;
long homingStart = 0;
long homingMaxSteps = 0;
bool homingBackingOff = false;
long stallSteps = 0;
long lastEncoderCount = 0;
long stepsAtLastCount = 0;
bool homingCounted = false;
int encoderKind = 0;
long travelSteps = 0;
long endZoneSteps = 0;

char line[LINE_CAPACITY];
byte lineLength = 0;
unsigned long lastReportMs = 0;
unsigned long lastMovingMs = 0;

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
  encoderKind = kind;
  encoder = encoderFor(kind);
  encoder->configure(pinA, pinB);
}

void configureHomeSwitch(int kind, int pin, int closing) {
  homeSwitch = kind == 1 ? static_cast<HomeSwitch*>(&limitSwitch) : static_cast<HomeSwitch*>(&noHomeSwitch);
  homeSwitch->configure(pin);
  closingDirection = closing < 0 ? -1 : 1;
  homing = HOMING_IDLE;
}

void finishHoming() {
  valve->stop();
  valve->setGentle(false);
  valve->setZero();
  encoder->reset();
  homing = HOMING_FOUND;
}

void startClosing() {
  homingBackingOff = false;
  homingCounted = false;
  lastEncoderCount = encoder->count();
  stepsAtLastCount = valve->position();
  valve->setGentle(true);
  valve->moveTo(homingStart + closingDirection * homingMaxSteps);
}

bool startHoming(long maxSteps, long stall, long backoff) {
  bool bySwitch = homeSwitch->state() != SWITCH_NONE;
  if (!bySwitch && (encoderKind == 0 || stall <= 0)) {
    return false;
  }
  if (homeSwitch->pressed()) {
    finishHoming();
    return true;
  }
  stallSteps = bySwitch ? 0 : stall;
  homingStart = valve->position();
  homingMaxSteps = maxSteps;
  homing = HOMING_SEARCHING;
  if (bySwitch || backoff <= 0) {
    startClosing();
    return true;
  }
  homingBackingOff = true;
  valve->setGentle(false);
  valve->moveBy(-closingDirection * backoff);
  return true;
}

void cancelHoming() {
  valve->setGentle(false);
  homingBackingOff = false;
  if (homing == HOMING_SEARCHING) {
    homing = HOMING_IDLE;
  }
}

bool stalled() {
  if (stallSteps <= 0) {
    return false;
  }
  long count = encoder->count();
  if (count != lastEncoderCount) {
    lastEncoderCount = count;
    stepsAtLastCount = valve->position();
    homingCounted = true;
    return false;
  }
  return homingCounted && labs(valve->position() - stepsAtLastCount) >= stallSteps;
}

void watchHomeSwitch() {
  homeSwitch->update();
  if (homing == HOMING_SEARCHING) {
    if (homingBackingOff) {
      if (valve->state() != ACTUATOR_MOVING) {
        startClosing();
      }
      return;
    }
    if (homeSwitch->pressed() || stalled()) {
      finishHoming();
    } else if (valve->state() != ACTUATOR_MOVING) {
      homing = HOMING_FAILED;
      valve->setGentle(false);
      valve->moveTo(homingStart);
    }
    return;
  }
  if (homeSwitch->pressed() && valve->state() == ACTUATOR_MOVING && valve->direction() == closingDirection) {
    valve->stop();
  }
}

bool handleConfiguration() {
  int paddle, reference, beam, threshold, kind, encoderKind, encoderA, encoderB, switchKind, switchPin, closing;
  int pins[4];
  unsigned long intervalUs;
  int fields = sscanf(line, "CFG %d %d %d %d %d %d %d %d %d %lu %d %d %d %d %d %d", &paddle, &reference, &beam,
                      &threshold, &kind, &pins[0], &pins[1], &pins[2], &pins[3], &intervalUs, &encoderKind, &encoderA,
                      &encoderB, &switchKind, &switchPin, &closing);
  if (fields != 16) {
    return false;
  }
  configureSensors(paddle, reference, beam, threshold);
  configureValve(kind, pins, intervalUs);
  configureEncoder(encoderKind, encoderA, encoderB);
  configureHomeSwitch(switchKind, switchPin, closing);
  configured = true;
  Serial.println(F("READY"));
  return true;
}

void handleLine() {
  long target;
  long stall = 0;
  long backoff = 0;
  unsigned long intervalUs;
  if (strcmp(line, "WHO?") == 0) {
    Serial.println(HELLO_LINE);
  } else if (strcmp(line, "RST") == 0) {
    resetCounters();
  } else if (strcmp(line, "STP") == 0) {
    cancelHoming();
    valve->stop();
  } else if (strcmp(line, "ZER") == 0) {
    cancelHoming();
    valve->setZero();
    encoder->reset();
    homing = HOMING_IDLE;
  } else if (sscanf(line, "HOM %ld %ld %ld", &target, &stall, &backoff) >= 1) {
    if (!startHoming(target, stall, backoff)) {
      Serial.println(F("ERR"));
    }
  } else if (sscanf(line, "MOV %ld", &target) == 1) {
    cancelHoming();
    valve->moveTo(target);
  } else if (sscanf(line, "JOG %ld", &target) == 1) {
    cancelHoming();
    valve->moveBy(target);
  } else if (sscanf(line, "SPD %lu", &intervalUs) == 1) {
    valve->setInterval(intervalUs);
  } else if (sscanf(line, "LIM %ld %ld", &target, &stall) == 2) {
    travelSteps = labs(target);
    endZoneSteps = labs(stall);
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
  Serial.print(encoder->count());
  Serial.print(' ');
  Serial.print(homeSwitch->state());
  Serial.print(' ');
  Serial.println(homing);
}

int encoderDirection() {
  unsigned long now = millis();
  if (valve->state() == ACTUATOR_MOVING) {
    lastMovingMs = now;
  }
  return now - lastMovingMs < ENCODER_GRACE_MS ? valve->direction() : 0;
}

void setup() {
  Serial.begin(115200);
  Serial.println(HELLO_LINE);
}

bool nearEndOfTravel() {
  if (valve->state() != ACTUATOR_MOVING || endZoneSteps <= 0) {
    return false;
  }
  long position = valve->position();
  int toward = valve->direction();
  bool closingNearSeat = toward == closingDirection && labs(position) <= endZoneSteps;
  long openEnd = -closingDirection * travelSteps;
  bool openingNearTop = travelSteps > 0 && toward == -closingDirection && labs(openEnd - position) <= endZoneSteps;
  return closingNearSeat || openingNearTop;
}

void softenEnds() {
  if (homing != HOMING_SEARCHING) {
    valve->setGentle(nearEndOfTravel());
  }
}

void loop() {
  readCommands();
  softenEnds();
  valve->update();
  encoder->update(encoderDirection());
  watchHomeSwitch();
  unsigned long now = millis();
  if (configured && now - lastReportMs >= REPORT_INTERVAL_MS) {
    lastReportMs = now;
    report(now);
  }
}
