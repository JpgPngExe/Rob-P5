import pandas as pd
import matplotlib.pyplot as plt

# Test start timestamp
start_time = 1797017710

# Load CSV files
angle = pd.read_csv(r"Files\Test2\Angle_monitor.csv")
position = pd.read_csv(r"Files\Test2\joint_states.csv")
velocity = pd.read_csv(r"Files\Test2\joint_states_vel.csv")

# Remove measurements before test start
angle = angle[angle["timestamp"] >= start_time].copy()
position = position[position["timestamp"] >= start_time].copy()
velocity = velocity[velocity["timestamp"] >= start_time].copy()

# Convert timestamps to elapsed time
for df in [angle, position, velocity]:
    df["time"] = df["timestamp"] - start_time


# ----------------------------------------
# Plot 1: Forearm angle
# ----------------------------------------

plt.figure(figsize=(12, 5))

# Plot IMU angle
plt.plot(
    angle["time"],
    angle["value"],
    linewidth=2,
    label="Forearm angle"
)

# Requirement limits
plt.axhline(
    y=-71,
    color="red",
    linestyle="--",
    label="Supination requirement (-71°)"
)

plt.axhline(
    y=51.4,
    color="green",
    linestyle="--",
    label="Pronation requirement (51.4°)"
)

plt.xlabel("Time [s]", fontsize=14)
plt.ylabel("Forearm angle [°]", fontsize=14)
plt.title("Forearm Range of Motion", fontsize=18)

# Only show the six attempts before the IMU malfunction
plt.xlim(0, 310)

plt.grid(True)
plt.legend(loc="lower left", fontsize=12)
plt.tick_params(axis="both", labelsize=12)
plt.tight_layout()


# ----------------------------------------
# Plot 2: Motor position and velocity
# ----------------------------------------

fig, ax = plt.subplots(2, 1, figsize=(12, 7), sharex=True)

# Motor position
ax[0].plot(
    position["time"],
    position["value"],
    linewidth=2
)

ax[0].set_ylabel("Motor position [rad]", fontsize=14)
ax[0].set_title("Motor Position and Velocity", fontsize=18)
ax[0].grid(True)
ax[0].tick_params(axis="both", labelsize=12)

# Motor velocity
ax[1].plot(
    velocity["time"],
    velocity["value"],
    linewidth=2
)

ax[1].set_xlabel("Time [s]", fontsize=14)
ax[1].set_ylabel("Motor velocity [rad/s]", fontsize=14)
ax[1].grid(True)
ax[1].tick_params(axis="both", labelsize=12)

# Show the same time interval
ax[1].set_xlim(0, 310)

plt.tight_layout()


# ----------------------------------------
# Table: Recorded ROM measurements
# ----------------------------------------

# Values recorded during testing
results = pd.DataFrame({
    "Attempt": [1, 2, 3],
    "Supination [°]": [-52, -55, -62],
    "Pronation [°]": [52, 69, 58]
})

print("\nROM Test Results:")
print(results.to_string(index=False))

# Show plots
plt.show()