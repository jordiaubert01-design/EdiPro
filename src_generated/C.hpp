/* Auto-generated Subsystem Class for C */
#ifndef C_HPP
#define C_HPP

#include "FreeRTOS.h"
#include "queue.h"

/* --- Extern Queue Declarations for System Wires --- */
extern QueueHandle_t queue_ed24b128__88784096;
extern QueueHandle_t queue__7d9c663c__13160cc1;

class C {
private:
    int Input1 = 0;
    int Output1 = 0;

public:
    C() {}
    void step() {
        if (queue_ed24b128__88784096 != NULL) {
            xQueueReceive(queue_ed24b128__88784096, (void *)&Input1, 0);
        }

        /* Continuous Process Logic */
        printf("%d",Input1)

        if (queue__7d9c663c__13160cc1 != NULL) {
            xQueueSend(queue__7d9c663c__13160cc1, (const void *)&Output1, 0);
        }
    }
};

#endif // C_HPP
