/* Auto-generated C Code from EdiPro Diagram SystemNew.c */
/* Generation Date: 2026-06-26 */
/* Coder : EdiCoder.py */
/* Author : J.Aubert */

#include <stdio.h>
#include <stdbool.h>
#include <string.h>
#include "MyLibrary.h"
#define MYCONST 11

#define TIME_QUANTA 10

/* --- State Enums --- */
typedef enum { A_On, A_Off } A_State_t;
typedef enum { B_State_2 } B_State_t;
typedef enum { SystemNew_State_5, SystemNew_State_6 } SystemNew_State_t;
typedef enum { SystemNew_State_5_State_0, SystemNew_State_5_State_1 } SystemNew_State_5_State_t;

/* --- State Variables --- */
A_State_t A_current_state = A_On;
B_State_t B_current_state = B_State_2;
SystemNew_State_t SystemNew_current_state = SystemNew_State_5;
SystemNew_State_5_State_t SystemNew_State_5_current_state = SystemNew_State_5_State_0;

/* --- Global Variables --- */
double wire_dcc834c2_cc01b954 = 0.0; // Inter-process connection variable
double wire_ed24b128__88784096 = 0.0; // Inter-process connection variable
double wire__7d9c663c__13160cc1 = 0.0; // Inter-process connection variable
double wire__48692aa3__2832ed61 = 0.0; // Inter-process connection variable

int IN = 0; // Top-level Port Component
int OUT = 0; // Top-level Port Component

/* --- Function Prototypes --- */
void A_step(void);
void B_step(void);
void C_step(void);

/* --- Process Implementations --- */
void A_step(void) {
    Input3 = wire__48692aa3__2832ed61; // Update local input variable from routing network

    /* Continuous Process Logic */
    printf("A");

    static int T = 0;

    switch(A_current_state) {
        case A_On:
            output = 10;
            if (T>1000) {
                A_current_state = A_Off;
                T = 0;
            }
            break;
        case A_Off:
            output=20;
            if (T>2000) {
                A_current_state = A_On;
                T = 0;
            }
            break;
    }
    T += TIME_QUANTA;
    wire_dcc834c2_cc01b954 = output; // Update local input variable from routing network
}


void B_step(void) {
    input = wire_dcc834c2_cc01b954; // Update local input variable from routing network

    /* Continuous Process Logic */
    printf("B");

    static int T = 0;

    switch(B_current_state) {
        case B_State_2:
            output = input * 2;
            break;
    }
    T += TIME_QUANTA;
    wire_ed24b128__88784096 = output; // Update local input variable from routing network
}


void C_step(void) {
    Input1 = wire_ed24b128__88784096; // Update local input variable from routing network

    /* Continuous Process Logic */
    printf("%d",Input1);

    wire__7d9c663c__13160cc1 = Output1; // Update local input variable from routing network
}


/* --- Main Program : SystemNew --- */
int SystemNew(void) 
{
    // Initialization logic

    while(1) {
        IN = wire__48692aa3__2832ed61; // Update local input variable from routing network
        A_step();
        B_step();
        C_step();
    
        static int T = 0;

        switch(SystemNew_current_state) {
            case SystemNew_State_5:
                /* --- Inner Nested State Machine Logic --- */
                switch(SystemNew_State_5_current_state) {
                    case SystemNew_State_5_State_0:
                        if (T>100) {
                            i=2;
                            SystemNew_State_5_current_state = SystemNew_State_5_State_1;
                            T = 0;
                        }
                        break;
                    case SystemNew_State_5_State_1:
                        if (T>100) {
                            i=3;
                            SystemNew_State_5_current_state = SystemNew_State_5_State_0;
                            T = 0;
                        }
                        break;
                }
                break;
            case SystemNew_State_6:
                break;
        }
        T += TIME_QUANTA;
        wire__7d9c663c__13160cc1 = OUT; // Update local input variable from routing network
        Sleep(TIME_QUANTA); // Windows API compatible capital-S Sleep
    }
    return 0;
}
