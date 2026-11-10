#pragma once

#include <Arduino.h>

enum SwitchState { SWITCH_NONE = 0, SWITCH_RELEASED = 1, SWITCH_PRESSED = 2 };

class HomeSwitch {
 public:
  virtual void configure(int pin) = 0;
  virtual void update() = 0;
  virtual SwitchState state() const = 0;

  bool pressed() const { return state() == SWITCH_PRESSED; }
};

class NoHomeSwitch : public HomeSwitch {
 public:
  void configure(int) override {}
  void update() override {}
  SwitchState state() const override { return SWITCH_NONE; }
};

class LimitSwitch : public HomeSwitch {
 public:
  void configure(int pin) override {
    pin_ = pin;
    pinMode(pin_, INPUT_PULLUP);
    stable_ = digitalRead(pin_) == LOW;
    reading_ = stable_;
    changedMs_ = millis();
  }

  void update() override {
    bool reading = digitalRead(pin_) == LOW;
    unsigned long now = millis();
    if (reading != reading_) {
      reading_ = reading;
      changedMs_ = now;
    } else if (reading_ != stable_ && now - changedMs_ >= DEBOUNCE_MS) {
      stable_ = reading_;
    }
  }

  SwitchState state() const override { return stable_ ? SWITCH_PRESSED : SWITCH_RELEASED; }

 private:
  static const unsigned long DEBOUNCE_MS = 5;

  int pin_ = -1;
  bool stable_ = false;
  bool reading_ = false;
  unsigned long changedMs_ = 0;
};
