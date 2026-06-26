/* Auto-generated Subsystem Class for A */
#ifndef A_HPP
#define A_HPP

#include "FreeRTOS.h"
#include "queue.h"

/* --- Extern Queue Declarations for System Wires --- */
extern QueueHandle_t queue__48692aa3__2832ed61;
extern QueueHandle_t queue_dcc834c2_cc01b954;

class A {
private:
    int output = 0;
    int Input3 = 0;
    int A_T = 0;
    enum A_State_t { A_On, A_Off };
    A_State_t A_current_state = A_On;

public:
    A() {}
    void step() {
        if (queue__48692aa3__2832ed61 != NULL) {
            xQueueReceive(queue__48692aa3__2832ed61, (void *)&Input3, 0);
        }

        /* Continuous Process Logic */
        printf("A")

        static int T = 0;

        switch(A_current_state) {
            case A_On:
                output = 10
                if (A_T>1000) {
                    A_current_state = A_Off;
                    A_T = 0;
                }
                break;
            case A_Off:
                output=20
                if (A_T>2000) {
                    A_current_state = A_On;
                    A_T = 0;
                }
                break;
        }
        A_T += TIME_QUANTA;
        if (queue_dcc834c2_cc01b954 != NULL) {
            xQueueSend(queue_dcc834c2_cc01b954, (const void *)&output, 0);
        }
    }
};

#endif // A_HPP
