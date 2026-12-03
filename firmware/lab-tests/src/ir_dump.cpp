#include <Arduino.h>
#include <IRremote.hpp>

#include "../../room-node/include/pins.h"

void setup() {
    Serial.begin(115200);
    IrReceiver.begin(PIN_IR_RECV);
    Serial.printf("Listening for IR on GPIO %d\n", PIN_IR_RECV);
}

void loop() {
    if (IrReceiver.decode()) {
        IrReceiver.printIRResultShort(&Serial);
        IrReceiver.resume();
    }
}
