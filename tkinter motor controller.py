import tkinter as tk
from tkinter import ttk, messagebox
from pymodbus.client import ModbusSerialClient
import threading
import time

# --- Configuration ---
PORT = "COM3"           # Change this to your actual port
BAUDRATE = 115200
PARITY = 'N'
STOPBITS = 1
BYTESIZE = 8
SLAVE_ID = 1
START_ADDRESS = 0

# Direction Enum 1: Near|Clockwise, 2: Far|CounterClockwise
DIRECTION_ENUM = {
    "NEAR_CLOCKWISE": 1,
    "FAR_COUNTERCLOCKWISE": 2
}

# Global Register Buffer
REGISTERS = [0x0000 for _ in range(16)]

# --- Modbus Client Setup ---
client = ModbusSerialClient(
    port=PORT,
    baudrate=BAUDRATE,
    parity=PARITY,
    stopbits=STOPBITS,
    bytesize=BYTESIZE,
    timeout=0.1  # Low timeout for UI responsiveness
)

# --- Modbus Functions (Adapted from your script) ---

def connect_modbus():
    if client.connect():
        status_label.config(text=f"Connected to {PORT}", foreground="green")
        return True
    else:
        status_label.config(text=f"Failed to connect to {PORT}", foreground="red")
        messagebox.showerror("Connection Error", f"Could not connect to {PORT}")
        return False

def send_move_relative(distance, speed, acceleration, direction):
    try:
        REGISTERS[0:2] = [0x0110, 0x0000]
        # Bitwise operations to map data to registers
        REGISTERS[8:13] = [
            direction & 0xFFFF, 
            (distance >> 16) & 0xFFFF, 
            distance & 0xFFFF, 
            speed & 0xFFFF, 
            acceleration & 0xFFFF
        ]
        
        result = client.write_registers(
            address=START_ADDRESS,
            values=REGISTERS,
            device_id=SLAVE_ID
        )
        if result.isError():
            print("Modbus Error:", result)
    except Exception as e:
        print(f"Communication Error: {e}")

def stop_motor_command():
    try:
        REGISTERS[0] = 0x0100
        REGISTERS[13] = 0  # Instant stop

        client.write_registers(
            address=START_ADDRESS,
            values=REGISTERS,
            device_id=SLAVE_ID
        )
        print("Stop command sent.")
    except Exception as e:
        print(f"Error stopping: {e}")

def get_motor_data():
    """Reads status and position."""
    if not client.connected:
        return None, False

    try:
        response = client.read_input_registers(
            address=START_ADDRESS,
            count=16,
            device_id=SLAVE_ID
        )
        if not response.isError():
            # Check Moving Bit (Bit 4 of Register 6)
            is_moving = bool(response.registers[6] & 0x10)
            
            # Calculate Position (Registers 8 and 9)
            pos_high = response.registers[8]
            pos_low = response.registers[9]
            position = (pos_high << 16) | pos_low
            
            return position, is_moving
    except Exception:
        pass
    return None, False

# --- UI Logic ---

def validate_inputs():
    """Helper to get integer values from text boxes."""
    try:
        steps = int(entry_steps.get())
        speed = int(entry_speed.get())
        accel = int(entry_accel.get())
        return steps, speed, accel
    except ValueError:
        messagebox.showerror("Input Error", "Please enter valid whole numbers for Steps, Speed, and Acceleration.")
        return None

def on_btn_forward():
    vals = validate_inputs()
    if vals:
        steps, speed, accel = vals
        print(f"Moving Forward: {steps} steps, Speed: {speed}, Accel: {accel}")
        send_move_relative(steps, speed, accel, DIRECTION_ENUM["NEAR_CLOCKWISE"])

def on_btn_backward():
    vals = validate_inputs()
    if vals:
        steps, speed, accel = vals
        print(f"Moving Backward: {steps} steps, Speed: {speed}, Accel: {accel}")
        send_move_relative(steps, speed, accel, DIRECTION_ENUM["FAR_COUNTERCLOCKWISE"])

def on_btn_stop():
    stop_motor_command()

def update_status_loop():
    """Poller to update position and status on the UI."""
    pos, moving = get_motor_data()
    
    if pos is not None:
        lbl_current_pos_val.config(text=str(pos))
        if moving:
            lbl_moving_status.config(text="MOVING", foreground="orange")
        else:
            lbl_moving_status.config(text="IDLE", foreground="grey")
    
    # Schedule next update in 500ms
    root.after(500, update_status_loop)

# --- GUI Setup ---

root = tk.Tk()
root.title("Modbus Motor Control")
root.geometry("400x450")

# Styles
style = ttk.Style()
style.configure("TButton", padding=6, font=('Helvetica', 10))
style.configure("Stop.TButton", foreground="red", font=('Helvetica', 12, 'bold'))

# 1. Connection Status
frame_status = ttk.LabelFrame(root, text="Connection")
frame_status.pack(pady=10, padx=10, fill="x")
status_label = ttk.Label(frame_status, text="Connecting...", font=("Arial", 10))
status_label.pack(pady=5)

# 2. Live Data
frame_data = ttk.LabelFrame(root, text="Live Status")
frame_data.pack(pady=5, padx=10, fill="x")

curr_pos_frame = ttk.Frame(frame_data)
curr_pos_frame.pack(fill="x", padx=5, pady=2)
ttk.Label(curr_pos_frame, text="Current Position:").pack(side="left")
lbl_current_pos_val = ttk.Label(curr_pos_frame, text="---", font=("Courier", 12, "bold"))
lbl_current_pos_val.pack(side="right")

moving_frame = ttk.Frame(frame_data)
moving_frame.pack(fill="x", padx=5, pady=2)
ttk.Label(moving_frame, text="Motor State:").pack(side="left")
lbl_moving_status = ttk.Label(moving_frame, text="---", font=("Arial", 10, "bold"))
lbl_moving_status.pack(side="right")

# 3. Parameters Input
frame_inputs = ttk.LabelFrame(root, text="Movement Parameters")
frame_inputs.pack(pady=10, padx=10, fill="x")

# Grid layout for inputs
ttk.Label(frame_inputs, text="Steps:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
entry_steps = ttk.Entry(frame_inputs)
entry_steps.insert(0, "1000")
entry_steps.grid(row=0, column=1, padx=5, pady=5)

ttk.Label(frame_inputs, text="Speed:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
entry_speed = ttk.Entry(frame_inputs)
entry_speed.insert(0, "1000")
entry_speed.grid(row=1, column=1, padx=5, pady=5)

ttk.Label(frame_inputs, text="Acceleration:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
entry_accel = ttk.Entry(frame_inputs)
entry_accel.insert(0, "1000")
entry_accel.grid(row=2, column=1, padx=5, pady=5)

# 4. Controls
frame_controls = ttk.Frame(root)
frame_controls.pack(pady=10, padx=10, fill="x")

btn_back = ttk.Button(frame_controls, text="<< Backward", command=on_btn_backward)
btn_back.pack(side="left", expand=True, fill="x", padx=2)

btn_fwd = ttk.Button(frame_controls, text="Forward >>", command=on_btn_forward)
btn_fwd.pack(side="left", expand=True, fill="x", padx=2)

# Stop button gets its own section for safety
btn_stop = ttk.Button(root, text="EMERGENCY STOP", style="Stop.TButton", command=on_btn_stop)
btn_stop.pack(pady=15, padx=20, fill="x")

# --- Startup Sequence ---
# Attempt connection after UI loads
root.after(100, connect_modbus)
# Start polling loop
root.after(1000, update_status_loop)

# Run
try:
    root.mainloop()
finally:
    if client.connected:
        client.close()
    print("Exiting...")