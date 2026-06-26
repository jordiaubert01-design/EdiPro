/* Auto-generated C Code from EdiPro Diagram C:/Users/IDJA01/Dropbox/Jordi/Programacio/EdiPro/examples/FTA.xdi */
/* Generation Date: 2026-06-16 */
#include <stdio.h>
#include <stdbool.h>
#include<windows.h>
/* Coder : PyCoder.py */
/* Author : IDJA01 */

#define TIME_QUANTA 10

/* --- State Enums --- */


/* --- State Variables --- */


/* --- Global Wire Variables --- */
double wire_c2511cd0__135e70bc = 0.0; // Connection variable
double wire__721187c8__7c41831a = 0.0; // Connection variable
double wire_f5f97f3f__0f5407fc = 0.0; // Connection variable
double wire__2f94589b__215d54fa = 0.0; // Connection variable
double wire__27878aa7__19eeccda = 0.0; // Connection variable

/* --- Function Prototypes --- */
void AND_step(void);
void OR_step(void);
void FTA_step(void);

/* --- Process Implementations --- */
void AND_step(void) {
    int Input1 = wire_c2511cd0__135e70bc;
    int Output1 = 0;
    int Input2 = wire__721187c8__7c41831a;

    /* Continuous Process Logic */
    Output1 = Input1 && Input2;

    wire_f5f97f3f__0f5407fc = Output1;
}

void OR_step(void) {
    int Input1 = wire_f5f97f3f__0f5407fc;
    int Output1 = 0;
    int Input2 = wire__2f94589b__215d54fa;

    /* Continuous Process Logic */
    Output1 = Input1 || Input2;;
    ;
    printf("out = %d\n", Output1);;

    wire__27878aa7__19eeccda = Output1;
}

void FTA_step(void) {
    bool IN1 = wire_c2511cd0__135e70bc;
    bool IN2 = wire__721187c8__7c41831a;
    bool IN3 = wire__2f94589b__215d54fa;
    int Output5 = 0;
    AND_step();
    OR_step();
    wire__27878aa7__19eeccda = Output5;
}


/* --- Main Program --- */
int main(void) {
    // Initialization logic here

    while(1) {
        FTA_step();
        sleep(TIME_QUANTA);
    }
    return 0;
}
