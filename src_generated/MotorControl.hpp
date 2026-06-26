/* Auto-generated Subsystem Class for MotorControl */
#ifndef MOTORCONTROL_HPP
#define MOTORCONTROL_HPP

#include "FreeRTOS.h"
#include "queue.h"

/* --- Extern Queue Declarations for System Wires --- */
extern QueueHandle_t queue__18948b75__9d2cabcd;

class MotorControl {
private:
    uint16_t Consigna = 0;
    int Output1 = 0;
    uint16_t Encoder = 0;
    int MotorControl_T = 0;
    enum MotorControl_State_t { MotorControl_Idle, MotorControl_Go_Down, MotorControl_Go_Up };
    MotorControl_State_t MotorControl_current_state = MotorControl_Idle;
    int MotorControl_Go_Down_T = 0; // Sub-state machine timer
    enum MotorControl_Go_Down_State_t { MotorControl_Go_Down_Start, MotorControl_Go_Down_Ramping_Up, MotorControl_Go_Down_Keep };
    MotorControl_Go_Down_State_t MotorControl_Go_Down_current_state = MotorControl_Go_Down_Start;

public:
    MotorControl() {}
    void step() {
        if (queue__18948b75__9d2cabcd != NULL) {
            xQueueReceive(queue__18948b75__9d2cabcd, (void *)&Consigna, 0);
        }
        static int T = 0;

        switch(MotorControl_current_state) {
            case MotorControl_Idle:
                enc_en = 0
                if (Consigna==PRESS_FW) {
                    MotorControl_current_state = MotorControl_Go_Down;
                    MotorControl_T = 0;
                }
                break;
            case MotorControl_Go_Down:
                enc_en = 1
                /* --- Inner Nested State Machine --- */
                switch(MotorControl_Go_Down_current_state) {
                    case MotorControl_Go_Down_Start:
                        pwm = 0
                        if (MotorControl_Go_Down_T>200) {
                            MotorControl_Go_Down_current_state = MotorControl_Go_Down_Ramping_Up;
                            MotorControl_Go_Down_T = 0;
                        }
                        break;
                    case MotorControl_Go_Down_Ramping_Up:
                        PWM_Motor(pwm)
                        if (MotorControl_Go_Down_T>40) {
                            pwm += 1;
                            MotorControl_Go_Down_current_state = MotorControl_Go_Down_Ramping_Up;
                            MotorControl_Go_Down_T = 0;
                        }
                        if (pwm>50) {
                            MotorControl_Go_Down_current_state = MotorControl_Go_Down_Keep;
                            MotorControl_Go_Down_T = 0;
                        }
                        break;
                    case MotorControl_Go_Down_Keep:
                        break;
                }
                MotorControl_Go_Down_T += TIME_QUANTA;
                break;
            case MotorControl_Go_Up:
                enc_en = 1
                break;
        }
        MotorControl_T += TIME_QUANTA;
    }
};

#endif // MOTORCONTROL_HPP
