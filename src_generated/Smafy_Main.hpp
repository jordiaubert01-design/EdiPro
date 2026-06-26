/* Auto-generated Subsystem Class for Smafy_Main */
#ifndef SMAFY_MAIN_HPP
#define SMAFY_MAIN_HPP

#include "FreeRTOS.h"
#include "queue.h"

/* --- Extern Queue Declarations for System Wires --- */
extern QueueHandle_t queue__18948b75__9d2cabcd;

class Smafy_Main {
private:
    EventGroupHandle_t Smafy_Events = 0;
    uint16_t Press = 0;
    uint16_t MotorState = 0;
    uint16_t Level_Waste = 0;
    int Smafy_Main_T = 0;
    enum Smafy_Main_State_t { Smafy_Main_Waiting, Smafy_Main_Contributing, Smafy_Main_Press };
    Smafy_Main_State_t Smafy_Main_current_state = Smafy_Main_Waiting;
    int Smafy_Main_Press_T = 0; // Sub-state machine timer
    enum Smafy_Main_Press_State_t { Smafy_Main_Press_Pressing, Smafy_Main_Press_Wait, Smafy_Main_Press_Homing, Smafy_Main_Press_Warning, Smafy_Main_Press_End_cycle };
    Smafy_Main_Press_State_t Smafy_Main_Press_current_state = Smafy_Main_Press_Pressing;

public:
    Smafy_Main() {}
    void step() {
        static int T = 0;

        switch(Smafy_Main_current_state) {
            case Smafy_Main_Waiting:
                if (1) {
                    Smafy_Main_current_state = Smafy_Main_Contributing;
                    Smafy_Main_T = 0;
                }
                break;
            case Smafy_Main_Contributing:
                if (Level_Waste > TOF_WASTE_THRESHOLD) {
                    Smafy_Main_current_state = Smafy_Main_Press;
                    Smafy_Main_T = 0;
                }
                break;
            case Smafy_Main_Press:
                /* --- Inner Nested State Machine --- */
                switch(Smafy_Main_Press_current_state) {
                    case Smafy_Main_Press_Pressing:
                        Press = PRESS_FW
                        if (Press_current > CURRENT_THRESHOLD || Press_EOR == 1) {
                            Smafy_Main_Press_current_state = Smafy_Main_Press_Wait;
                            Smafy_Main_Press_T = 0;
                        }
                        break;
                    case Smafy_Main_Press_Wait:
                        Press = PRESS_HOLD
                        if (Smafy_Main_Press_T > T_HOLD_PRESS) {
                            Smafy_Main_Press_current_state = Smafy_Main_Press_Homing;
                            Smafy_Main_Press_T = 0;
                        }
                        break;
                    case Smafy_Main_Press_Homing:
                        Press = PRESS_BW
                        if (Smafy_Main_Press_T>12000) {
                            Smafy_Main_Press_current_state = Smafy_Main_Press_Warning;
                            Smafy_Main_Press_T = 0;
                        }
                        if (TopEOR == 1) {
                            Smafy_Main_Press_current_state = Smafy_Main_Press_End_cycle;
                            Smafy_Main_Press_T = 0;
                        }
                        break;
                    case Smafy_Main_Press_Warning:
                        OutOfService = 6;
                        break;
                    case Smafy_Main_Press_End_cycle:
                        End_cycle = 1;
                        OutOfService = 0
                        break;
                }
                Smafy_Main_Press_T += TIME_QUANTA;
                if (1) {
                    Smafy_Main_current_state = Smafy_Main_Contributing;
                    Smafy_Main_T = 0;
                }
                break;
        }
        Smafy_Main_T += TIME_QUANTA;
        if (queue__18948b75__9d2cabcd != NULL) {
            xQueueSend(queue__18948b75__9d2cabcd, (const void *)&Press, 0);
        }
    }
};

#endif // SMAFY_MAIN_HPP
