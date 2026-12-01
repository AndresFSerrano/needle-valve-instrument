#pragma once

#include <Arduino.h>
#include <Wire.h>

class LcdDisplay {
 public:
  static const byte COLUMNS = 16;
  static const byte ROWS = 2;

  bool begin() {
    Wire.begin();
    Wire.setClock(400000);
    Wire.setWireTimeout(3000, true);
    address_ = findAddress();
    if (address_ == 0) {
      return false;
    }
    delay(50);
    sendNibble(0x30, false);
    delayMicroseconds(4500);
    sendNibble(0x30, false);
    delayMicroseconds(4500);
    sendNibble(0x30, false);
    delayMicroseconds(150);
    sendNibble(0x20, false);
    command(0x28);
    command(0x0C);
    command(0x06);
    command(0x01);
    delay(2);
    memset(shown_, ' ', sizeof(shown_));
    memset(wanted_, ' ', sizeof(wanted_));
    return true;
  }

  bool ready() const { return address_ != 0; }

  void show(byte row, const char* text) {
    byte column = 0;
    while (column < COLUMNS && text[column] != '\0') {
      wanted_[row][column] = text[column];
      column++;
    }
    while (column < COLUMNS) {
      wanted_[row][column++] = ' ';
    }
  }

  void refreshOne() {
    if (address_ == 0) {
      return;
    }
    for (byte i = 0; i < COLUMNS * ROWS; i++) {
      byte cell = (cursor_ + i) % (COLUMNS * ROWS);
      byte row = cell / COLUMNS;
      byte column = cell % COLUMNS;
      if (wanted_[row][column] != shown_[row][column]) {
        writeAt(row, column, wanted_[row][column]);
        shown_[row][column] = wanted_[row][column];
        cursor_ = cell + 1;
        return;
      }
    }
  }

 private:
  static const byte BACKLIGHT = 0x08;
  static const byte ENABLE = 0x04;
  static const byte REGISTER_SELECT = 0x01;

  byte findAddress() {
    const byte candidates[] = {0x27, 0x3F};
    for (byte candidate : candidates) {
      Wire.beginTransmission(candidate);
      if (Wire.endTransmission() == 0) {
        return candidate;
      }
    }
    return 0;
  }

  void sendNibble(byte nibble, bool data) {
    byte bits = (nibble & 0xF0) | BACKLIGHT | (data ? REGISTER_SELECT : 0);
    Wire.beginTransmission(address_);
    Wire.write(bits | ENABLE);
    Wire.write(bits);
    Wire.endTransmission();
  }

  void appendByte(byte value, bool data) {
    byte flags = BACKLIGHT | (data ? REGISTER_SELECT : 0);
    byte high = (value & 0xF0) | flags;
    byte low = ((value << 4) & 0xF0) | flags;
    Wire.write(high | ENABLE);
    Wire.write(high);
    Wire.write(low | ENABLE);
    Wire.write(low);
  }

  void command(byte value) {
    Wire.beginTransmission(address_);
    appendByte(value, false);
    Wire.endTransmission();
    delayMicroseconds(50);
  }

  void writeAt(byte row, byte column, char character) {
    Wire.beginTransmission(address_);
    appendByte(0x80 | (row * 0x40 + column), false);
    appendByte(character, true);
    Wire.endTransmission();
  }

  byte address_ = 0;
  byte cursor_ = 0;
  char shown_[ROWS][COLUMNS];
  char wanted_[ROWS][COLUMNS];
};
