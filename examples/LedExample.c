/* Auto-generated C Code from EdiPro Diagram D:/Dropbox/Jordi/Programacio/EdiPro/examples/led_blink.xdi */
/* Generation Date: 2026-05-16 */
#include <stdio.h>
#include <stdbool.h>
/* Coder : PyCoder.py */
/* Author : IDJA01 */

#define TIME_QUANTA 10

/* --- State Enums --- */
typedef enum { OFF, ON } ActivateLed_State_t;
typedef enum { waiting, char_pressed } GetChar_State_t;

/* --- State Variables --- */
ActivateLed_State_t ActivateLed_current_state = OFF;
GetChar_State_t GetChar_current_state = waiting;

/* --- Global Wire Variables --- */
double wire__5f4922ef__2de66ed0 = 0.0; // Connection variable

/* --- Function Prototypes --- */
void ActivateLed_step(void);
void GetChar_step(void);
void LedExample_step(void);

/* --- Process Implementations --- */
void ActivateLed_step(void) {
    char key = wire__5f4922ef__2de66ed0;
    static int T = 0;

    switch(ActivateLed_current_state) {
        case OFF:
            if (key == ' ') {
                LED = ON;
                ActivateLed_current_state = ON;
                T = 0;
            }
            break;
        case ON:
            if (key == ' ') {
                LED = OFF;
                ActivateLed_current_state = OFF;
                T = 0;
            }
            break;
    }
    T += TIME_QUANTA;
}

void GetChar_step(void) {
    char out = 0;
    static int T = 0;

    switch(GetChar_current_state) {
        case waiting:
            if (Serial.available() > 0) {
                out = Serial.read();
                GetChar_current_state = char_pressed;
                T = 0;
            }
            break;
        case char_pressed:
            if (true) {
                out = 0;
                GetChar_current_state = waiting;
                T = 0;
            }
            break;
    }
    T += TIME_QUANTA;
    wire__5f4922ef__2de66ed0 = out;
}

void LedExample_step(void) {
    ActivateLed_step();
    GetChar_step();
}


/* --- Main Program --- */
int main(void) {
    // Initialization logic here

    while(1) {
        LedExample_step();
        sleep(TIME_QUANTA);
    }
    return 0;
}
