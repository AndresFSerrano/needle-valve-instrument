#pragma once

#include <Arduino.h>

class PositionEncoder {
 public:
  virtual void configure(int pinA, int pinB) = 0;
  virtual void update(int direction) = 0;
  virtual void reset() = 0;
  virtual long count() const = 0;
};

class NoEncoder : public PositionEncoder {
 public:
  void configure(int, int) override {}
  void update(int) override {}
  void reset() override {}
  long count() const override { return 0; }
};

class QuadratureEncoder : public PositionEncoder {
 public:
  void configure(int pinA, int pinB) override {
    if (pinA != pinA_ || pinB != pinB_) {
      count_ = 0;
    }
    pinA_ = pinA;
    pinB_ = pinB;
    pinMode(pinA_, INPUT_PULLUP);
    pinMode(pinB_, INPUT_PULLUP);
    state_ = readState();
  }

  void update(int) override {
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

class SingleChannelEncoder : public PositionEncoder {
 public:
  void configure(int pin, int) override {
    if (pin != pin_) {
      count_ = 0;
    }
    pin_ = pin;
    pinMode(pin_, INPUT_PULLUP);
    level_ = digitalRead(pin_);
    candidate_ = level_;
  }

  void update(int direction) override {
    int current = digitalRead(pin_);
    unsigned long now = micros();
    if (current != candidate_) {
      candidate_ = current;
      candidateSinceUs_ = now;
      return;
    }
    if (candidate_ == level_ || now - candidateSinceUs_ < SETTLE_US) {
      return;
    }
    level_ = candidate_;
    if (level_ == HIGH) {
      count_ += direction;
    }
  }

  void reset() override { count_ = 0; }

  long count() const override { return count_; }

 private:
  static const unsigned long SETTLE_US = 500;

  int pin_ = -1;
  int level_ = HIGH;
  int candidate_ = HIGH;
  unsigned long candidateSinceUs_ = 0;
  long count_ = 0;
};
