/* Auto-generated Subsystem Class for B */
#ifndef B_HPP
#define B_HPP

#include "FreeRTOS.h"
#include "queue.h"

/* --- Extern Queue Declarations for System Wires --- */
extern QueueHandle_t queue_ed24b128__88784096;
extern QueueHandle_t queue_dcc834c2_cc01b954;

class B {
private:
    int input = 0;
    int output = 0;
    int B_T = 0;
    enum B_State_t { B_State_2 };
    B_State_t B_current_state = B_State_2;

public:
    B() {}
    void step() {
        if (queue_dcc834c2_cc01b954 != NULL) {
            xQueueReceive(queue_dcc834c2_cc01b954, (void *)&input, 0);
        }

        /* Continuous Process Logic */
        printf("B")

        static int T = 0;

        switch(B_current_state) {
            case B_State_2:
                output = input * 2
                break;
        }
        B_T += TIME_QUANTA;
        if (queue_ed24b128__88784096 != NULL) {
            xQueueSend(queue_ed24b128__88784096, (const void *)&output, 0);
        }
    }
};

#endif // B_HPP
