#include <EEPROM.h>

#include "home_switch.h"
#include "lcd_display.h"
#include "position_encoder.h"
#include "valve_actuator.h"

const unsigned long REPORT_INTERVAL_MS = 10;
const unsigned long MIN_BLOCKED_US = 300;
const unsigned long ENCODER_GRACE_MS = 200;
const byte LINE_CAPACITY = 72;
const char HELLO_LINE[] = "HELLO needle-valve-instrument 11";
const unsigned long BLOWER_INTERVAL_MS = 20;
const byte KNOB_READINGS = 8;
const byte KNOB_SCALE_BITS = 4;
const long KNOB_SMOOTHING = 8;
const int KNOB_DEADBAND = 3;
const unsigned long BUTTON_SETTLE_MS = 30;
const unsigned long RATE_SLOT_MS = 250;
const byte RATE_SLOTS = 5;
const unsigned long DISPLAY_INTERVAL_MS = 500;
const byte STORED_MARK = 0xA5;
const byte STORED_SLOTS = 4;

volatile unsigned long paddlePulses = 0;
volatile unsigned long referencePulses = 0;
volatile unsigned long blockedSinceUs = 0;
volatile unsigned long hallPulses = 0;
volatile uint8_t* hallInput = nullptr;
volatile uint8_t hallMask = 0;
volatile bool hallLevel = true;

int paddlePin = -1;
int referencePin = -1;
int beamChannel = 0;
int thresholdChannel = 1;
bool configured = false;
bool replaying = false;

int hallPin = -1;
int blowerPin = -1;
int knobChannel = -1;
int openButtonPin = -1;
int closeButtonPin = -1;
bool displayWanted = false;
bool knobInverted = false;
long stepsPerPosition = 0;
int blowerDuty = -1;
long knobFiltered = -1;
unsigned long lastBlowerMs = 0;
long pulsesPerLiter[3] = {0, 0, 0};

struct Button {
  int pin;
  bool level;
  bool candidate;
  unsigned long sinceMs;
};

Button openButton = {-1, HIGH, HIGH, 0};
Button closeButton = {-1, HIGH, HIGH, 0};

LcdDisplay display;
unsigned long rateCounts[3][RATE_SLOTS];
byte rateSlot = 0;
byte rateFilled = 0;
unsigned long lastRateMs = 0;
unsigned long lastDisplayMs = 0;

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

void onPinChange() {
  if (hallInput == nullptr) {
    return;
  }
  bool level = (*hallInput & hallMask) != 0;
  if (hallLevel && !level) {
    hallPulses++;
  }
  hallLevel = level;
}

ISR(PCINT0_vect) { onPinChange(); }
ISR(PCINT1_vect) { onPinChange(); }
ISR(PCINT2_vect) { onPinChange(); }

void resetCounters() {
  noInterrupts();
  paddlePulses = 0;
  referencePulses = 0;
  hallPulses = 0;
  interrupts();
  rateFilled = 0;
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

void releaseHall() {
  if (hallPin < 0 || digitalPinToPCICR(hallPin) == nullptr) {
    return;
  }
  *digitalPinToPCMSK(hallPin) &= ~_BV(digitalPinToPCMSKbit(hallPin));
}

void configureHall(int pin) {
  releaseHall();
  noInterrupts();
  hallInput = nullptr;
  hallPin = pin;
  interrupts();
  if (pin < 0 || digitalPinToPCICR(pin) == nullptr) {
    return;
  }
  pinMode(pin, INPUT_PULLUP);
  noInterrupts();
  hallInput = portInputRegister(digitalPinToPort(pin));
  hallMask = digitalPinToBitMask(pin);
  hallLevel = (*hallInput & hallMask) != 0;
  *digitalPinToPCICR(pin) |= _BV(digitalPinToPCICRbit(pin));
  *digitalPinToPCMSK(pin) |= _BV(digitalPinToPCMSKbit(pin));
  interrupts();
}

void configureButton(Button& button, int pin) {
  button.pin = pin;
  button.level = HIGH;
  button.candidate = HIGH;
  if (pin >= 0) {
    pinMode(pin, INPUT_PULLUP);
  }
}

void configureBlower(int pin, int channel) {
  if (blowerPin >= 0 && blowerPin != pin) {
    analogWrite(blowerPin, 0);
  }
  blowerPin = pin;
  knobChannel = channel;
  blowerDuty = -1;
  knobFiltered = -1;
  if (blowerPin >= 0) {
    pinMode(blowerPin, OUTPUT);
  }
}

void configureDisplay(bool wanted) {
  if (wanted && !display.ready()) {
    display.begin();
  }
  displayWanted = wanted && display.ready();
}

bool handleExtras() {
  int hall, blower, knob, openPin, closePin, lcd;
  int inverted = 0;
  long steps;
  if (sscanf(line, "EXT %d %d %d %d %d %d %ld %d", &hall, &blower, &knob, &openPin, &closePin, &lcd, &steps,
             &inverted) < 7) {
    return false;
  }
  knobInverted = inverted == 1;
  knobFiltered = -1;
  configureHall(hall);
  configureBlower(blower, knob);
  configureButton(openButton, openPin);
  configureButton(closeButton, closePin);
  configureDisplay(lcd == 1);
  stepsPerPosition = labs(steps);
  return true;
}

bool handleCalibration() {
  long hall, paddle, reference;
  if (sscanf(line, "CAL %ld %ld %ld", &hall, &paddle, &reference) != 3) {
    return false;
  }
  pulsesPerLiter[0] = hall;
  pulsesPerLiter[1] = paddle;
  pulsesPerLiter[2] = reference;
  return true;
}

int storedSlot() {
  if (strncmp(line, "CFG ", 4) == 0) {
    return 0;
  }
  if (strncmp(line, "EXT ", 4) == 0) {
    return 1;
  }
  if (strncmp(line, "CAL ", 4) == 0) {
    return 2;
  }
  if (strncmp(line, "LIM ", 4) == 0) {
    return 3;
  }
  return -1;
}

void storeLine() {
  int slot = storedSlot();
  if (replaying || slot < 0) {
    return;
  }
  int base = slot * (LINE_CAPACITY + 1);
  EEPROM.update(base, STORED_MARK);
  for (byte i = 0; i < LINE_CAPACITY; i++) {
    EEPROM.update(base + 1 + i, line[i]);
    if (line[i] == '\0') {
      return;
    }
  }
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
  if (!replaying) {
    Serial.println(F("READY"));
  }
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
  } else if (!handleExtras() && !handleCalibration() && !handleConfiguration()) {
    Serial.println(F("ERR"));
    return;
  }
  storeLine();
}

void replayStoredLines() {
  replaying = true;
  for (byte slot = 0; slot < STORED_SLOTS; slot++) {
    int base = slot * (LINE_CAPACITY + 1);
    if (EEPROM.read(base) != STORED_MARK) {
      continue;
    }
    for (byte i = 0; i < LINE_CAPACITY; i++) {
      line[i] = EEPROM.read(base + 1 + i);
    }
    line[LINE_CAPACITY - 1] = '\0';
    handleLine();
  }
  replaying = false;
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
  unsigned long hall = hallPulses;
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
  Serial.print(homing);
  Serial.print(' ');
  Serial.print(hall);
  Serial.print(' ');
  Serial.println(blowerDuty);
}

void driveBlower(unsigned long now) {
  if (blowerPin < 0 || knobChannel < 0 || now - lastBlowerMs < BLOWER_INTERVAL_MS) {
    return;
  }
  lastBlowerMs = now;
  long reading = 0;
  for (byte i = 0; i < KNOB_READINGS; i++) {
    reading += analogRead(knobChannel);
  }
  reading = (reading << KNOB_SCALE_BITS) / KNOB_READINGS;
  knobFiltered = knobFiltered < 0 ? reading : knobFiltered + (reading - knobFiltered) / KNOB_SMOOTHING;
  int duty = constrain((knobFiltered >> KNOB_SCALE_BITS) >> 2, 0, 255);
  if (knobInverted) {
    duty = 255 - duty;
  }
  bool atEnd = duty == 0 || duty == 255;
  if (blowerDuty < 0 || abs(duty - blowerDuty) >= KNOB_DEADBAND || (atEnd && duty != blowerDuty)) {
    blowerDuty = duty;
    analogWrite(blowerPin, blowerDuty);
  }
}

bool pressed(Button& button, unsigned long now) {
  if (button.pin < 0) {
    return false;
  }
  bool current = digitalRead(button.pin);
  if (current != button.candidate) {
    button.candidate = current;
    button.sinceMs = now;
    return false;
  }
  if (current == button.level || now - button.sinceMs < BUTTON_SETTLE_MS) {
    return false;
  }
  button.level = current;
  return current == LOW;
}

void stepValve(int towardOpening) {
  if (stepsPerPosition <= 0 || homing == HOMING_SEARCHING) {
    return;
  }
  long opening = -closingDirection * valve->position();
  long target = opening + towardOpening * stepsPerPosition;
  long limit = travelSteps > 0 ? travelSteps : target;
  target = constrain(target, 0L, limit);
  valve->moveTo(-closingDirection * target);
}

void readButtons(unsigned long now) {
  if (pressed(openButton, now)) {
    stepValve(1);
  }
  if (pressed(closeButton, now)) {
    stepValve(-1);
  }
}

void sampleRates(unsigned long now) {
  if (now - lastRateMs < RATE_SLOT_MS) {
    return;
  }
  lastRateMs = now;
  noInterrupts();
  unsigned long counts[3] = {hallPulses, paddlePulses, referencePulses};
  interrupts();
  for (byte channel = 0; channel < 3; channel++) {
    rateCounts[channel][rateSlot] = counts[channel];
  }
  rateSlot = (rateSlot + 1) % RATE_SLOTS;
  if (rateFilled < RATE_SLOTS) {
    rateFilled++;
  }
}

void formatFlow(char* out, byte channel, bool present) {
  if (!present || pulsesPerLiter[channel] <= 0 || rateFilled < RATE_SLOTS) {
    strcpy(out, "----");
    return;
  }
  byte newest = (rateSlot + RATE_SLOTS - 1) % RATE_SLOTS;
  unsigned long pulses = rateCounts[channel][newest] - rateCounts[channel][rateSlot];
  float seconds = (RATE_SLOTS - 1) * RATE_SLOT_MS / 1000.0;
  float litersPerMinute = pulses * 60.0 / (pulsesPerLiter[channel] * seconds);
  if (litersPerMinute >= 99.95) {
    strcpy(out, " >99");
  } else {
    dtostrf(litersPerMinute, 4, litersPerMinute < 9.995 ? 2 : 1, out);
  }
}

void formatPercent(char* out, long value, bool present) {
  if (!present) {
    strcpy(out, "---");
    return;
  }
  snprintf(out, 4, "%3ld", constrain(value, 0L, 100L));
}

void composeDisplay(unsigned long now) {
  if (!displayWanted) {
    return;
  }
  display.refreshOne();
  if (now - lastDisplayMs < DISPLAY_INTERVAL_MS) {
    return;
  }
  lastDisplayMs = now;
  char hall[8], paddle[8], reference[8], opening[5], blower[5];
  char text[20];
  formatFlow(hall, 0, hallPin >= 0);
  formatFlow(paddle, 1, paddlePin >= 0);
  formatFlow(reference, 2, referencePin >= 0);
  long openingSteps = -closingDirection * valve->position();
  formatPercent(opening, travelSteps > 0 ? openingSteps * 100 / travelSteps : 0, travelSteps > 0);
  formatPercent(blower, blowerDuty * 100L / 255, blowerDuty >= 0);
  snprintf(text, sizeof(text), "H%s I%s L/m", hall, paddle);
  display.show(0, text);
  snprintf(text, sizeof(text), "S%s V%s B%s", reference, opening, blower);
  display.show(1, text);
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
  replayStoredLines();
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
  driveBlower(now);
  readButtons(now);
  sampleRates(now);
  composeDisplay(now);
  if (configured && now - lastReportMs >= REPORT_INTERVAL_MS) {
    lastReportMs = now;
    report(now);
  }
}
