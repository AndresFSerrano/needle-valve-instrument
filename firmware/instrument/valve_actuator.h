#pragma once

#include <Arduino.h>

enum ActuatorState { ACTUATOR_NONE = 0, ACTUATOR_IDLE = 1, ACTUATOR_MOVING = 2 };

class ValveActuator {
 public:
  virtual void configure(const int* pins, unsigned long intervalUs) = 0;
  virtual void moveTo(long target) = 0;
  virtual void moveBy(long steps) = 0;
  virtual void setInterval(unsigned long intervalUs) = 0;
  virtual void stop() = 0;
  virtual void setZero() = 0;
  virtual void update() = 0;
  virtual long position() const = 0;
  virtual int direction() const = 0;
  virtual ActuatorState state() const = 0;
  virtual void setGentle(bool) {}
};

class NoValve : public ValveActuator {
 public:
  void configure(const int*, unsigned long) override {}
  void moveTo(long) override {}
  void moveBy(long) override {}
  void setInterval(unsigned long) override {}
  void stop() override {}
  void setZero() override {}
  void update() override {}
  long position() const override { return 0; }
  int direction() const override { return 0; }
  ActuatorState state() const override { return ACTUATOR_NONE; }
};

class StepperValve : public ValveActuator {
 public:
  void configure(const int* pins, unsigned long intervalUs) override {
    intervalUs_ = intervalUs;
    prepare(pins);
    energize(false);
    energized_ = false;
  }

  void moveTo(long target) override { target_ = target; }

  void moveBy(long steps) override { target_ += steps; }

  void setInterval(unsigned long intervalUs) override { intervalUs_ = intervalUs; }

  void stop() override { target_ = current_; }

  void setZero() override {
    current_ = 0;
    target_ = 0;
  }

  void update() override {
    if (current_ == target_) {
      if (energized_) {
        energize(false);
        energized_ = false;
      }
      return;
    }
    unsigned long now = micros();
    if (now - lastStepUs_ < intervalUs_) {
      return;
    }
    lastStepUs_ = now;
    if (!energized_) {
      energize(true);
      energized_ = true;
    }
    bool forward = target_ > current_;
    step(forward);
    direction_ = forward ? 1 : -1;
    current_ += direction_;
  }

  long position() const override { return current_; }

  int direction() const override { return direction_; }

  ActuatorState state() const override { return current_ == target_ ? ACTUATOR_IDLE : ACTUATOR_MOVING; }

 protected:
  virtual void prepare(const int* pins) = 0;
  virtual void energize(bool on) = 0;
  virtual void step(bool forward) = 0;

 private:
  long current_ = 0;
  long target_ = 0;
  unsigned long intervalUs_ = 2000;
  unsigned long lastStepUs_ = 0;
  bool energized_ = false;
  int direction_ = 1;
};

class StepDirValve : public StepperValve {
 protected:
  void prepare(const int* pins) override {
    stepPin_ = pins[0];
    directionPin_ = pins[1];
    enablePin_ = pins[2];
    pinMode(stepPin_, OUTPUT);
    pinMode(directionPin_, OUTPUT);
    pinMode(enablePin_, OUTPUT);
  }

  void energize(bool on) override { digitalWrite(enablePin_, on ? LOW : HIGH); }

  void step(bool forward) override {
    digitalWrite(directionPin_, forward ? HIGH : LOW);
    digitalWrite(stepPin_, HIGH);
    delayMicroseconds(5);
    digitalWrite(stepPin_, LOW);
  }

 private:
  int stepPin_ = -1;
  int directionPin_ = -1;
  int enablePin_ = -1;
};

class FourPhaseValve : public StepperValve {
 protected:
  void prepare(const int* pins) override {
    for (byte index = 0; index < COILS; index++) {
      pins_[index] = pins[index];
      pinMode(pins_[index], OUTPUT);
    }
  }

  void energize(bool on) override {
    if (on) {
      writePhase();
      return;
    }
    for (byte index = 0; index < COILS; index++) {
      digitalWrite(pins_[index], LOW);
    }
  }

  void setGentle(bool gentle) override {
    gentle_ = gentle;
  }

  void step(bool forward) override {
    phase_ = (phase_ + (forward ? 1 : PHASES - 1)) % PHASES;
    writePhase();
  }

 private:
  static const byte COILS = 4;
  static const byte PHASES = 4;

  void writePhase() {
    static const byte SEQUENCE[PHASES] = {0b0011, 0b0110, 0b1100, 0b1001};
    static const byte WAVE[PHASES] = {0b0001, 0b0010, 0b0100, 0b1000};
    byte coils = gentle_ ? WAVE[phase_] : SEQUENCE[phase_];
    for (byte index = 0; index < COILS; index++) {
      digitalWrite(pins_[index], bitRead(coils, index));
    }
  }

  int pins_[COILS] = {-1, -1, -1, -1};
  byte phase_ = 0;
  bool gentle_ = false;
};
