import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D

# Load corresponding landmark coordinates from two files
x1, y1, z1 = np.loadtxt("C:/Users/C J ~/Downloads/landmark example 1.txt", delimiter=",", unpack=True)
x2, y2, z2 = np.loadtxt("C:/Users/C J ~/PycharmProjects/PythonProject/files for examples/landmark example 2.txt", delimiter=",", unpack=True)

# Compute coordinate differences
dx = x2 - x1
dy = y2 - y1
dz = z2 - z1

# Euclidean displacement of each landmark
distance = np.sqrt(dx**2 + dy**2 + dz**2)

# Plot displacement
plt.figure()
plt.plot(distance, marker="o")
plt.xlabel("Landmark Index")
plt.ylabel("Displacement")
plt.title("Landmark Displacement Between Scans")
plt.grid(True)

# 3D visualization
fig = plt.figure()
ax = fig.add_subplot(111, projection="3d")
ax.scatter(x1,y1,z1,label="Scan 1")
ax.scatter(x2,y2,z2,label="Scan 2")
for i in range(len(x1)):
    ax.plot([x1[i],x2[i]],[y1[i],y2[i]],[z1[i],z2[i]])
ax.set_xlabel("X")
ax.set_ylabel("Y")
ax.set_zlabel("Z")
ax.legend()
plt.show()
