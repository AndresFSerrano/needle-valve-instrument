#pragma once

#include <Arduino.h>

class PositionEncoder {
 public:
  virtual void configure(int pinA, int pinB) = 0;
  virtual void update() = 0;
  virtual void reset() = 0;
  virtual long count() const = 0;
};

class NoEncoder : public PositionEncoder {
 public:
  void configure(int, int) override {}
  void update() override {}
  void reset() override {}
  long count() const override { return 0; }
};

class QuadratureEncoder : public PositionEncoder {
 public:
  void configure(int pinA, int pinB) override {
    pinA_ = pinA;
    pinB_ = pinB;
    pinMode(pinA_, INPUT_PULLUP);
    pinMode(pinB_, INPUT_PULLUP);
    state_ = readState();
    count_ = 0;
  }

  void update() override {
    static const int8_t TRANSITIONS[16] = {0, 1, -1, 0, -1, 0, 0, 1, 1, 0, 0, -1, 0, -1, 1, 0};
    byte current = readState();
    if (current != state_) {
      count_ += TRANSITIONS[(state_ << 2) | current];
      state_ = current;
    }
  }

  void reset() override { count_ = 0; }

  long count() const override { return count_; }

 private:
  byte readState() const { return (digitalRead(pinA_) << 1) | digitalRead(pinB_); }

  int pinA_ = -1;
  int pinB_ = -1;
  byte state_ = 0;
  long count_ = 0;
};
