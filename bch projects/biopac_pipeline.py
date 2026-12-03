import biopacndt
import csv
import threading
from collections import deque

LAB_IP = "10.27.107.209"
CONTROL_PORT = 15010


SAMPLE_RATE = 2000.0
DT = 1.0 / SAMPLE_RATE
BIAS_CALIBRATION_DURATION = 5.0
WINDOW_DURATION = 0.25
ROTATION_THRESHOLD = 0.20
START_CONFIRMATIONS = 2
STOP_CONFIRMATIONS = 3


GYRO_Y_INDEX = 4
GYRO_X_INDEX = 5
GYRO_Z_INDEX = 6


bias_x_samples = []
bias_y_samples = []
bias_z_samples = []

bias_x = None
bias_y = None
bias_z = None

bias_calibration_complete = False

previous_corrected_x = None
previous_corrected_y = None
previous_corrected_z = None

previous_time = None

total_rotation_x = 0.0
total_rotation_y = 0.0
total_rotation_z = 0.0

rotation_event_number = 0

OUTPUT_FILE = r"C:\Users\C J ~\PycharmProjects\PythonProject\phone gyro\csv outputs\live_gyro_data.csv_5"
RESULTS_FILE = r"C:\Users\C J ~\PycharmProjects\PythonProject\phone gyro\csv outputs\rotation_results.csv"

acquisition_finished = threading.Event()

csv_file = None
csv_writer = None
results_file = None
results_writer = None

sample_count = 0

def find_gyro_channels(acq_server):

    analog_channels = acq_server.GetChannels("analog")

    gyro_x_channel = None
    gyro_y_channel = None
    gyro_z_channel = None

    for channel in analog_channels:

        print(f"Found analog channel: "f"Index={channel.Index}")

        if channel.Index == GYRO_X_INDEX:
            gyro_x_channel = channel

        elif channel.Index == GYRO_Y_INDEX:
            gyro_y_channel = channel

        elif channel.Index == GYRO_Z_INDEX:
            gyro_z_channel = channel

    if gyro_x_channel is None:
        raise RuntimeError("Could not find GYRO_X.")

    if gyro_y_channel is None:
        raise RuntimeError("Could not find GYRO_Y")

    if gyro_z_channel is None:
        raise RuntimeError("COuld not find GYRO_Z")

    return (gyro_x_channel, gyro_y_channel, gyro_z_channel)

class rotation_detector:

    def __init__(self):

        self.samples = deque()
        self.rotating = False
        self.current_axis = None
        self.event_start = None
        self.start_count = 0
        self.stop_count = 0
        self.events = []
        self.event_samples = []


    def add_sample(self, timestamp, x, y, z):

        self.samples.append((timestamp, x, y, z))

        cutoff = timestamp - WINDOW_DURATION

        while self.samples and self.samples[0][0] < cutoff:
            self.samples.popleft()

        if self.rotating:
            self.event_samples.append((timestamp, x, y, z))

        if len(self.samples) < 2:
            return None

        return self.analyze_window(timestamp)

    def analyze_window(self, timestamp):

        x_activity = sum(abs(sample[1])
            for sample in self.samples) / len(self.samples)
        y_activity = sum(abs(sample[2])
            for sample in self.samples) / len(self.samples)
        z_activity = sum(abs(sample[3])
            for sample in self.samples) / len(self.samples)

        activities = {"X": x_activity,"Y": y_activity,"Z": z_activity}
        dominant_axis = max(activities,key=activities.get)
        dominant_value = activities[dominant_axis]

        if dominant_value >= ROTATION_THRESHOLD:

            self.stop_count = 0

            if not self.rotating:

                self.start_count += 1

                if self.start_count >= START_CONFIRMATIONS:
                    self.rotating = True
                    self.current_axis = dominant_axis
                    self.start_count = 0
                    self.stop_count = 0
                    self.event_samples = list(self.samples)
                    self.event_start = self.samples[0][0]

                    print()
                    print("=" * 60)
                    print("ROTATION STARTED")
                    print(f"Dominant Axis: {self.current_axis}")
                    print(f"Start Time: {self.event_start:.4f} s")
                    print("=" * 60)
                    print()
            else:

                self.start_count = 0

        else:

            self.start_count = 0

            if self.rotating:

                self.stop_count += 1

                if (self.stop_count >= STOP_CONFIRMATIONS ):

                    return self.finalize_active_event()



        return None


    def finalize_active_event(self):

        # No event is active.
        if not self.rotating:
            return None

        if len(self.event_samples) < 2:
            return None

        event_end = self.event_samples[-1][0]
        event = {"axis": self.current_axis,
            "start": self.event_start,
            "end": event_end,
            "duration": (event_end - self.event_start),
            "samples": list(self.event_samples)}
        self.events.append(event)
        self.rotating = False
        self.current_axis = None
        self.event_start = None
        self.event_samples = []
        self.start_count = 0
        self.stop_count = 0
        return event

rotation_detector_instance=rotation_detector()

def integrate_event_axis(samples, axis, bias=None, scale=None):

    if len(samples) < 2:
        return 0.0

    axis_index = {"X": 1,"Y": 2,"Z": 3}
    index = axis_index[axis]
    total_angle = 0.0

    for i in range(1, len(samples)):

        previous_time = samples[i - 1][0]
        current_time = samples[i][0]
        dt = current_time - previous_time
        previous_rate = samples[i - 1][index]
        current_rate = samples[i][index]

        if bias is not None:

            bias_value = bias[axis.lower()]
            previous_rate -= bias_value
            current_rate -= bias_value

        if scale is not None:

            scale_value = scale[axis.lower()]

            previous_rate *= scale_value
            current_rate *= scale_value

        total_angle += ((previous_rate + current_rate) / 2) * dt

    return total_angle

def print_rotation_event(event, event_number):

    global bias_x
    global bias_y
    global bias_z

    axis = event["axis"]
    samples = event["samples"]

    bias = {"x": bias_x,"y": bias_y,"z": bias_z}
    raw_angle_degrees = integrate_event_axis(samples,axis)
    corrected_angle_degrees = integrate_event_axis(samples,axis,bias=bias)

    correction_difference = (corrected_angle_degrees- raw_angle_degrees)
    print()
    print("=" * 60)
    print(f"ROTATION EVENT {event_number} COMPLETE")
    print("=" * 60)
    print()
    print(f"Axis: {axis}")
    print(f"Start: {event['start']:.4f} s")
    print(f"End: {event['end']:.4f} s")
    print(f"Duration: {event['duration']:.4f} s")
    print(f"Samples: {len(samples)}")
    print()
    print("BIAS PER AXIS (deg/s)")
    print("=" * 60)
    print(f"X bias: {bias_x:.8f} deg/s")
    print(f"Y bias: {bias_y:.8f} deg/s")
    print(f"Z bias: {bias_z:.8f} deg/s")
    print()
    print("RAW ROTATION:")
    print(f"{raw_angle_degrees:.4f}°")
    print()
    print("BIAS CORRECTION:")
    print(f"{correction_difference:.4f}°")
    print()
    print("BIAS-CORRECTED ROTATION:")
    print(f"{corrected_angle_degrees:.4f}°")

def process_live_data(hardware_index,frame,channels_in_slice):

    calibration_status = "CALIBRATING"

    global sample_count
    global csv_writer
    global bias_x_samples
    global bias_y_samples
    global bias_z_samples
    global bias_x
    global bias_y
    global bias_z
    global bias_calibration_complete
    global rotation_event_number
    global previous_corrected_x
    global previous_corrected_y
    global previous_corrected_z
    global previous_time
    global total_rotation_x
    global total_rotation_y
    global total_rotation_z

    channel_values = {}

    for i, channel in enumerate(channels_in_slice):
        if channel.Type == "analog":
            channel_values[channel.Index] = frame[i]

    if (GYRO_X_INDEX not in channel_values or GYRO_Y_INDEX not in channel_values or GYRO_Z_INDEX not in channel_values):

        return

    gyro_x = channel_values[GYRO_X_INDEX]
    gyro_y = channel_values[GYRO_Y_INDEX]
    gyro_z = channel_values[GYRO_Z_INDEX]
    time_seconds = (hardware_index / SAMPLE_RATE)

    if time_seconds < BIAS_CALIBRATION_DURATION:

        calibration_status="CALIBRATING"

        bias_x_samples.append(gyro_x)
        bias_y_samples.append(gyro_y)
        bias_z_samples.append(gyro_z)

        corrected_x = None
        corrected_y = None
        corrected_z = None
        total_rotation_x_to_save = None
        total_rotation_y_to_save = None
        total_rotation_z_to_save = None
        dominant_axis_to_save = None

    else:

        calibration_status = "COLLECTING"

        total_rotation_x_to_save = total_rotation_x
        total_rotation_y_to_save = total_rotation_y
        total_rotation_z_to_save = total_rotation_z

        dominant_axis_to_save = rotation_detector_instance.current_axis

        if not bias_calibration_complete:

            bias_x = (sum(bias_x_samples)/ len(bias_x_samples))
            bias_y = (sum(bias_y_samples)/ len(bias_y_samples))
            bias_z = (sum(bias_z_samples)/ len(bias_z_samples))

            bias_calibration_complete = True

            print()
            print("=" * 60)
            print("BIAS CALIBRATION COMPLETE")
            print("=" * 60)
            print(f"Bias X: {bias_x:.6f} deg/s")
            print(f"Bias Y: {bias_y:.6f} deg/s")
            print(f"Bias Z: {bias_z:.6f} deg/s")
            print("=" * 60)
            print("Beginning bias-corrected data collection...")
            print("=" * 60)
            print()

        corrected_x = gyro_x - bias_x
        corrected_y = gyro_y - bias_y
        corrected_z = gyro_z - bias_z

        if previous_time is not None:

            dt = time_seconds - previous_time

            if dt > 0:
                total_rotation_x += ((previous_corrected_x + corrected_x) / 2) * dt

                total_rotation_y += ((previous_corrected_y + corrected_y) / 2) * dt

                total_rotation_z += ((previous_corrected_z + corrected_z) / 2) * dt


        previous_corrected_x = corrected_x
        previous_corrected_y = corrected_y
        previous_corrected_z = corrected_z

        previous_time = time_seconds
        dominant_axis_to_save = rotation_detector_instance.current_axis

        completed_event = rotation_detector_instance.add_sample(time_seconds, corrected_x, corrected_y, corrected_z)

        if completed_event is not None:
            rotation_event_number += 1
            print_rotation_event(completed_event,rotation_event_number)

    csv_writer.writerow([hardware_index,time_seconds,calibration_status,
        gyro_x,gyro_y,gyro_z,bias_x,bias_y,bias_z,
        corrected_x, corrected_y,corrected_z,
        total_rotation_x_to_save, total_rotation_y_to_save, total_rotation_z_to_save, dominant_axis_to_save])

    sample_count += 1

    if sample_count % 200 == 0:

        if not bias_calibration_complete:
            print(f"Calibrating... "f"{time_seconds:.3f} / "f"{BIAS_CALIBRATION_DURATION:.3f} s")

        else:
            print(f"Time: {time_seconds:.4f} s | "
                   f"Raw X: {gyro_x:.6f} | "f"Raw Y: {gyro_y:.6f} | "f"Raw Z: {gyro_z:.6f} | "
                f"Bias Corrected X: {corrected_x:.3f} deg/s | "f"Bias Corrected Y: {corrected_y:.3f} deg/s | "f"Bias Corrected Z: {corrected_z:.3f} deg/s")

            print(f"Total Rotation -> "
                f"X: {total_rotation_x:.3f}° | "f"Y: {total_rotation_y:.3f}° | "f"Z: {total_rotation_z:.3f}° | ")

def acquisition_closed():


    print()
    print("=" * 60)
    print("ACQKNOWLEDGE DATA CONNECTION CLOSED")
    print("=" * 60)

    acquisition_finished.set()

def connect_to_acqknowledge():

    print("=" * 60)
    print("CONNECTING TO ACQKNOWLEDGE")
    print("=" * 60)
    print(f"Target IP: {LAB_IP}")
    print(f"Control port: {CONTROL_PORT}")

    acq_server = biopacndt.AcqNdtServer(LAB_IP,CONTROL_PORT)

    print("Control connection established.")

    return acq_server

def configure_gyro_delivery(acq_server):

    print()
    print("=" * 60)
    print("CONFIGURING GYROSCOPE CHANNELS")
    print("=" * 60)

    gyro_x_channel, gyro_y_channel, gyro_z_channel = (find_gyro_channels(acq_server))
    all_channels = acq_server.GetAllChannels()

    for channel in all_channels:

        acq_server.Deliver(channel,False)

    acq_server.Deliver(gyro_x_channel, True)
    acq_server.Deliver(gyro_y_channel,True)
    acq_server.Deliver(gyro_z_channel,True)
    gyro_channels = [gyro_x_channel,gyro_y_channel,gyro_z_channel]

    print()
    print("Enabled for delivery:")
    print(f"GYRO_X -> analog index "f"{GYRO_X_INDEX}")
    print(f"GYRO_Y -> analog index "f"{GYRO_Y_INDEX}")
    print(f"GYRO_Z -> analog index "f"{GYRO_Z_INDEX}")

    data_port = (acq_server.getSingleConnectionModePort())

    print()
    print(f"NDT data port: {data_port}")

    return gyro_channels, data_port

def start_data_server(data_port,gyro_channels):

    data_server = biopacndt.AcqNdtDataServer(data_port,gyro_channels)
    data_server.RegisterCallback( "gyro_data",process_live_data)
    data_server.RegisterCloseCallback("acquisition_closed",acquisition_closed)
    data_server.Start()

    print()
    print("=" * 60)
    print("GYROSCOPE RECEIVER READY")
    print("=" * 60)
    print("Waiting for acquisition to begin...")

    return data_server

if __name__ == "__main__":
    data_server = None
    try:
        acq_server = (connect_to_acqknowledge())
        gyro_channels, data_port = (configure_gyro_delivery(acq_server))

        csv_file = open(OUTPUT_FILE,"w",newline="")
        csv_writer = csv.writer(csv_file)
        csv_writer.writerow(["hardware_index","time_seconds", "status",
            "raw_x_deg_per_sec","raw_y_deg_per_sec","raw_z_deg_per_sec",
            "bias_x_deg_per_sec","bias_y_deg_per_sec","bias_z_deg_per_sec",
            "bias_corrected_x_deg_per_sec","bias_corrected_y_deg_per_sec",
            "bias_corrected_z_deg_per_sec","total_rotation_x_deg",
            "total_rotation_y_deg","total_rotation_z_deg","dominant_axis"])

        data_server = (start_data_server(data_port,gyro_channels))
        acquisition_finished.wait()

    except KeyboardInterrupt:

        print()
        print("Program manually stopped.")

    except Exception as error:

        print()
        print("=" * 60)
        print("ERROR")
        print("=" * 60)
        print(error)

    finally:

        if csv_file is not None:
            csv_file.close()

        if results_file is not None:
            results_file.close()

        print()
        print("Cleaning up...")

        if data_server is not None:
            try:
                data_server.Stop()
            except Exception:
                pass

        if csv_file is not None:
            csv_file.close()

        print(f"Samples recorded: "f"{sample_count}")
        print(f"Saved to: {OUTPUT_FILE}")
        print("Program finished.")