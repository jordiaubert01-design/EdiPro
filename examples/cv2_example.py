import cv2
import numpy as np
import time
import sys

# --- Global Wire Variables (Connections) ---
# wire_[start_port_id_short]_[end_port_id_short]
wire_frame_to_input = None      # Connects webcamRead.frame to Sharpen.input_image 
wire_output_to_show = None      # Connects Sharpen.output_image to showImage.img 

# --- Global Process State Variables ---
# webcamRead context
webcamRead_current_state = "State_2"
vc = None

# Sharpen context
Sharpen_current_state = "State_2"

# showImage context
showImage_current_state = "State_2"

# --- Process Implementations ---

def webcamRead_step():
    global webcamRead_current_state, vc, wire_frame_to_input
    
    # 1. Initialization (from init_action) 
    if vc is None:
        vc = cv2.VideoCapture(0)
        if not vc.isOpened():
            print("Error: Could not open webcam.")
            return

    # 2. State Machine Logic 
    if webcamRead_current_state == "State_2":
        # Action: rval,frame = vc.read()
        rval, frame = vc.read()
        
        # 3. Write Phase: Push to Output Port 'frame' [cite: 281, 284]
        if rval:
            wire_frame_to_input = frame

def Sharpen_step():
    global Sharpen_current_state, wire_frame_to_input, wire_output_to_show
    
    # 1. Read Phase: Pull from Input Port 'input_image' [cite: 282, 284]
    input_image = wire_frame_to_input

    # 2. State Machine Logic 
    if Sharpen_current_state == "State_2":
        if input_image is not None:
            # Action: output_image = cv2.GaussianBlur(image, (5, 5), 0) 
            # Note: Mapping XML 'image' to port variable 'input_image'
            output_image = cv2.GaussianBlur(input_image, (5, 5), 0)
            
            # 3. Write Phase: Push to Output Port 'output_image' [cite: 282, 284]
            wire_output_to_show = output_image

def showImage_step():
    global showImage_current_state, wire_output_to_show
    
    # 1. Read Phase: Pull from Input Port 'img' [cite: 283, 284]
    img = wire_output_to_show

    # 2. State Machine Logic [cite: 283]
    if showImage_current_state == "State_2":
        if img is not None:
            # Action: cv.imshow('img',img) [cite: 283]
            cv2.imshow('EdiPro CV2 Output', img)

def Root_step():
    """Main hierarchical execution loop."""
    # Call sub-processes in order of data flow or definition
    webcamRead_step()
    Sharpen_step()
    showImage_step()

# --- Main Program Loop ---
if __name__ == "__main__":
    print("EdiPro Execution Started. Press 'q' to exit.")
    
    try:
        while True:
            Root_step()
            
            # Standard OpenCV exit condition
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
                
            # Optional: control loop frequency (e.g., 30 FPS)
            # time.sleep(0.033)
            
    except KeyboardInterrupt:
        print("\nExecution stopped by user.")
    finally:
        # Cleanup
        if vc is not None:
            vc.release()
        cv2.destroyAllWindows()
        