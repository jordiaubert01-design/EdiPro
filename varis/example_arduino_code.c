/*
 * State Machine Implementation with Millis() Timing
 * Based on Diagram image_4ce85d.png
 */

// Output Pin Definitions
const int PIN_HEATER = 2;
const int PIN_PUMP   = 3;
const int PIN_VALVE1 = 4;
const int PIN_VALVE2 = 5;
const int PIN_VALVE3 = 6;

// State Definitions
enum State {
  START,
  PUMPING,
  PURGING,
  HOLD,
  END
};

State currentState = START;
int repeats = 0;              // Entry point: repeats=0
unsigned long stateStartTime; // Tracks when we entered the current state

// Sensor Simulation (Replace with actual analogRead logic)
float currentPressure = 0.0; 

void setup() {
  pinMode(PIN_HEATER, OUTPUT);
  pinMode(PIN_PUMP,   OUTPUT);
  pinMode(PIN_VALVE1, OUTPUT);
  pinMode(PIN_VALVE2, OUTPUT);
  pinMode(PIN_VALVE3, OUTPUT);
  
  stateStartTime = millis(); // Initialize timer
  Serial.begin(9600);
}

void loop() {
  unsigned long currentTime = millis();
  unsigned long elapsedTime = currentTime - stateStartTime;

  switch (currentState) {
    
    case START:
      // State Actions: Heater ON, Pump OFF
      digitalWrite(PIN_HEATER, HIGH);
      digitalWrite(PIN_PUMP,   LOW);
      
      // Transition tr1 [t > 1000ms]
      if (elapsedTime > 1000) { 
        transitionTo(PUMPING);
      }
      break;

    case PUMPING:
      // State Actions: Pump OFF
      digitalWrite(PIN_PUMP, LOW);
      
      // Transition tr1 [pressure > 2bar]
      if (currentPressure > 2.0) {
        transitionTo(PURGING);
      }
      break;

    case PURGING:
      // State Actions: Pump OFF
      digitalWrite(PIN_PUMP, LOW);
      
      // Transition tr1 [t > 500s && pressure < 2bar]
      // 500s = 500000ms
      if (elapsedTime > 500000UL && currentPressure < 2.0) {
        transitionTo(HOLD);
      }
      break;

    case HOLD:
      // State Actions: Pump OFF
      digitalWrite(PIN_PUMP, LOW);
      
      // Transition tr1 [repeats < 9] -> Back to START
      if (repeats < 9) {
        repeats++; 
        transitionTo(START);
      } else {
        transitionTo(END);
      }
      break;

    case END:
      // Final State Actions
      digitalWrite(PIN_PUMP, LOW);
      digitalWrite(PIN_HEATER, LOW);
      break;
  }
}

// Helper function to handle state changes and reset the timer
void transitionTo(State newState) {
  currentState = newState;
  stateStartTime = millis(); // Reset the clock for the new state
}

void setValves(int v1, int v2, int v3) {
  digitalWrite(PIN_VALVE1, v1);
  digitalWrite(PIN_VALVE2, v2);
  digitalWrite(PIN_VALVE3, v3);
}
