import requests
import csv
import time
from collections import deque


PHONE_IP = "http://10.0.0.100"

filename = r"C:\Users\C J ~\PycharmProjects\PythonProject\phone gyro\csv outputs\nexttes.csv"

WINDOW_DURATION = 0.25

ROTATION_THRESHOLD = 0.20

START_CONFIRMATIONS = 2

STOP_CONFIRMATIONS = 3

BIAS_CALIBRATION_DURATION = 5.0

REFERENCE_ANGLE = 90

def log_output(text):
    print(text)

    with open(filename, "a", encoding="utf-8") as file:
        file.write(text)
        file.write("\n")

    file.flush()

def integrate_axis(samples, axis, bias=None, scale = None):

    if len(samples) < 2:
        return 0.0

    axis_index = {"X": 1, "Y":2, "Z":3}

    index = axis_index[axis]
    angle = 0.0

    for i in range(1, len(samples)):

        t_previous = samples[i - 1][0]
        t_current = samples[i][0]
        dt = t_current - t_previous
        rate_previous = samples[i - 1][index]
        rate_current = samples[i][index]

        if bias is not None:

            bias_value = bias[axis.lower()]
            rate_previous -= bias_value
            rate_current -= bias_value

        if scale is not None:
                scale_value = scale[axis.lower()]
                rate_previous *= scale_value
                rate_current *= scale_value

        angle += ((rate_previous + rate_current)/ 2) * dt

    return angle

def radians_to_degrees(angle_radians):

    return angle_radians * (180.0 / 3.141592653589793)

class BiasCalibrator:

    def __init__(self):

        self.stationary_samples = []

    def add_sample(self, timestamp, x, y, z):

        self.stationary_samples.append((timestamp, x, y, z))


    def calculate_bias(self):

        if not self.stationary_samples:
            raise ValueError("No stationary samples were collected.")
        x_bias = (sum(sample[1]for sample in self.stationary_samples)
                  / len(self.stationary_samples))
        y_bias = (sum(sample[2]for sample in self.stationary_samples)
                  / len(self.stationary_samples))
        z_bias = (sum(sample[3] for sample in self.stationary_samples)
                  / len(self.stationary_samples))
        return {"x":x_bias, "y":y_bias, "z":z_bias}


class RotationDetector:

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
            if self.rotating:
                self.event_samples.append((timestamp,x,y,z))

            cutoff = timestamp - WINDOW_DURATION

            while(self.samples and self.samples[0][0] < cutoff ):
                self.samples.popleft()

            if len(self.samples) < 2:
                return None

            return self.analyze_window(timestamp)

        def analyze_window(self, timestamp):

            x_activity = (sum(abs(sample[1])for sample in self.samples)
            /len(self.samples))

            y_activity = (sum(abs(sample[2])for sample in self.samples)
                        /len(self.samples))

            z_activity = (sum(abs(sample[3])for sample in self.samples)
                          /len(self.samples))

            activities = {"X":x_activity, "Y":y_activity, "Z":z_activity}
            dominant_axis = max(activities,key=activities.get)
            dominant_value = activities[dominant_axis]

            if dominant_value >= ROTATION_THRESHOLD:

                self.stop_count = 0

                if not self.rotating:

                    self.start_count += 1

                    if (self.start_count>=START_CONFIRMATIONS):
                        self.rotating = True
                        self.current_axis = (dominant_axis)

                        self.event_samples = list(self.samples)

                        self.event_start = (self.samples[0][0])

                        print()
                        print("=" * 50)
                        print("ROTATION STARTED")
                        print("=" * 50)

                        print(f"Axis: "f"{self.current_axis}" )
                        print(f"Start time: "f"{self.event_start:.4f} s")
                        print("=" * 50)

                else:

                    if (dominant_axis!=self.current_axis):

                        if (dominant_value>activities[self.current_axis]*1.5):
                            self.current_axis = (dominant_axis)

            else:

                self.start_count = 0

                if self.rotating:

                    self.stop_count += 1

                    if (self.stop_count>=STOP_CONFIRMATIONS):
                        event_end = (self.samples[-1][0])

                        event = {
                            "axis":
                                self.current_axis,
                            "start":
                                self.event_start,
                            "end":
                                event_end,
                            "duration":
                                (event_end - self.event_start),
                            "samples":
                                list(self.event_samples)
                        }

                        self.events.append(event)


                        print()
                        print("=" * 50)
                        print("ROTATION FINISHED")
                        print("=" * 50)

                        print(f"Axis: "f"{event['axis']}")
                        print(f"Start: "f"{event['start']:.4f} s")
                        print(f"End: "f"{event['end']:.4f} s")
                        print(f"Duration: "f"{event['duration']:.4f} s")
                        print("=" * 50)
                        print()

                        self.rotating = False
                        self.current_axis = None
                        self.event_start = None
                        self.event_samples = []
                        self.stop_count = 0

                        return event

            return None


last_time = -1
detector = RotationDetector()
bias_calibrator = BiasCalibrator()

bias_start_time = None

bias_complete = False

bias = None

print()
print("Waiting for phyphox experiment...")
print("Start the experiment on your phone.")
print()


with open(filename,"w",newline="") as file:

    writer = csv.writer(file)
    writer.writerow(["time","gyroX","gyroY","gyroZ"])
    measuring = True

    while True:

        try:
            response = requests.get(PHONE_IP+"/get?gyro_time&gyroX&gyroY&gyroZ",timeout=1)
            data = response.json()


            time_buffer = data["buffer"]["gyro_time"]["buffer"]
            x_buffer = data["buffer"]["gyroX"]["buffer"]
            y_buffer = data["buffer"]["gyroY"]["buffer"]
            z_buffer = data["buffer"]["gyroZ"]["buffer"]


            if len(time_buffer) == 0 or len(x_buffer) == 0 or len(y_buffer) == 0 or len(z_buffer) == 0:
                time.sleep(0.001)
                continue

            time_value = float(time_buffer[-1])
            x_value = float(x_buffer[-1])
            y_value = float(y_buffer[-1])
            z_value = float(z_buffer[-1])

            if time_value <= last_time:
                time.sleep(0.001)
                continue

            writer.writerow([time_value, x_value, y_value, z_value])
            file.flush()

            if bias_start_time is None:
                bias_start_time = time_value

            calibration_elapsed = time_value - bias_start_time

            if calibration_elapsed < BIAS_CALIBRATION_DURATION:
                bias_calibrator.add_sample(time_value, x_value, y_value, z_value)

                print(f"Calibrating... {calibration_elapsed:.2f} / {BIAS_CALIBRATION_DURATION:.2f} s")

                last_time = time_value
                continue

            if not bias_complete:
                bias = bias_calibrator.calculate_bias()
                bias_complete = True

                print()
                print("=" * 50)
                print("BIAS CALIBRATION COMPLETE")
                print("=" * 50)
                print(f"X bias: {bias['x']:.8f} rad/s")
                print(f"Y bias: {bias['y']:.8f} rad/s")
                print(f"Z bias: {bias['z']:.8f} rad/s")
                print("Samples used: " + str(len(bias_calibrator.stationary_samples)))
                print("=" * 50)
                print("Rotation detection is now active.")
                print()

            print(
                f"Time: {time_value:.4f} s | X: {x_value:.6f} rad/s | Y: {y_value:.6f} rad/s | Z: {z_value:.6f} rad/s")

            detector.add_sample(time_value, x_value, y_value, z_value)

            last_time = time_value
            time.sleep(0.001)

        except requests.exceptions.RequestException as error:

            print()
            print("Connection error:",error)

            break

        except (KeyError,IndexError,TypeError,ValueError) as error:
            print()
            print("Data error:",error)
            print("Phyphox response:")

            try:

                print(response.text[:1000])

            except:

                pass


            break


print()
print("Experiment finished.")

print()
print("Gyroscope data saved to:")

print(filename)

if bias_complete:

    print()
    print("=" * 60)
    print("FINAL BIAS VALUES")
    print("=" * 60)
    print(f"X bias: "f"{bias['x']:.8f} rad/s")
    print(f"Y bias: "f"{bias['y']:.8f} rad/s")
    print(f"Z bias: "f"{bias['z']:.8f} rad/s")
    print("=" * 60)

print()
print("=" * 60)
print("ANGULAR ROTATION RESULTS")
print("=" * 60)

if not detector.events:
    print("No rotation events detected.")
else:

    for number, event in enumerate(detector.events,start=1):
        axis = event["axis"]

        samples = event["samples"]

        raw_angle_radians = (integrate_axis(samples,axis))

        raw_angle_degrees = (radians_to_degrees(raw_angle_radians))

        corrected_angle_radians = (integrate_axis(samples,axis,bias))
        corrected_angle_degrees = (radians_to_degrees(corrected_angle_radians) )
        correction_difference = (corrected_angle_degrees-raw_angle_degrees)
        event_scale_factor = (REFERENCE_ANGLE / corrected_angle_degrees)
        scale_corrected_radians = ((corrected_angle_radians) * (event_scale_factor))
        scale_corrected_degrees = radians_to_degrees(scale_corrected_radians)

        output = f"""
        
        BIAS PER AXIS (rad/s)
         ============================================================
         X bias: {bias['x']:.8f} rad/s"
         Y bias: {bias['y']:.8f} rad/s"
         Z bias: {bias['z']:.8f} rad/s"
        ============================================================
        Event {number}
        ============================================================

        Axis: {axis}
        Start: {event['start']:.4f}s
        End: {event['end']:.4f}s
        Duration: {event['duration']:.4f}s
        Samples: {len(samples)}
        
        REFERENCE ANGLE:
        {REFERENCE_ANGLE:.4f}deg

        RAW ROTATION:
        {raw_angle_degrees:.4f}deg
        
        BIAS CORRECTION:
        {correction_difference:.4f}deg

        BIAS-CORRECTED ROTATION:
        {corrected_angle_degrees:.4f}deg

        EVENT SCALE FACTOR:
        {event_scale_factor:.8f}
        
        SCALE + BIAS CORRECTED ROTATION:
        {scale_corrected_degrees:.4f}deg
        ============================================================
        """

        with open(filename, "a", newline="") as file:
            file.write(output)

        print()
        print(f"Event {number}")
        print("-" * 60)
        print(f"Axis: "f"{axis}")
        print(f"Start: "f"{event['start']:.4f} s")
        print(f"End: "f"{event['end']:.4f} s")
        print(f"Duration: "f"{event['duration']:.4f} s")
        print(f"Samples: "f"{len(samples)}")
        print()
        print("RAW ROTATION:")
        print(f"{raw_angle_radians:.8f} rad")
        print(f"{raw_angle_degrees:.4f}°")
        print()
        print("BIAS-CORRECTED ROTATION:")
        print(f"{corrected_angle_radians:.8f} rad")
        print(f"{corrected_angle_degrees:.4f}°")
        print()
        print("BIAS CORRECTION:")
        print(f"{correction_difference:.4f}°")
        print("-" * 60)
        print()
        print("SCALE FACTOR USED:")
        print(f"{event_scale_factor:.8}")
        print()
        print("BIAS + SCALE CORRECTED ROTATION:")
        print(f"{scale_corrected_radians:.8f} rad")
        print(f"{scale_corrected_degrees:.4f}°")
        print("-" * 60)
        print()
        print("EVENT SCALE FACTOR:")
        print(f"{event_scale_factor:.8f}")
print()
print("Angular rotation analysis complete.")




