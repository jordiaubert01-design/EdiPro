/* Auto-generated Coordinating Main Runner */
#include "FreeRTOS.h"
#include "task.h"
#include "queue.h"
#include "A.hpp"
#include "B.hpp"
#include "C.hpp"

#define TIME_QUANTA 10

/* --- Instantiated Global FreeRTOS Queues --- */
QueueHandle_t queue_dcc834c2_cc01b954 = NULL; // Inter-process FreeRTOS channel
QueueHandle_t queue_ed24b128__88784096 = NULL; // Inter-process FreeRTOS channel
QueueHandle_t queue__7d9c663c__13160cc1 = NULL; // Inter-process FreeRTOS channel
QueueHandle_t queue__48692aa3__2832ed61 = NULL; // Inter-process FreeRTOS channel

/* --- System Loop Context Function --- */
int SystemNew_run(void) {
    /* --- Initialize Routing Queues --- */
    queue_dcc834c2_cc01b954 = xQueueCreate(5, sizeof(int));
    queue_ed24b128__88784096 = xQueueCreate(5, sizeof(int));
    queue__7d9c663c__13160cc1 = xQueueCreate(5, sizeof(int));
    queue__48692aa3__2832ed61 = xQueueCreate(5, sizeof(int));

    /* --- Instantiate Subsystem Classes --- */
    A a_instance;
    B b_instance;
    C c_instance;

    /* --- Main Architectural Processing Pipeline Loop --- */
    while(1) {
        a_instance.step();
        b_instance.step();
        c_instance.step();

        vTaskDelay(pdMS_TO_TICKS(TIME_QUANTA));
    }
    return 0;
}
