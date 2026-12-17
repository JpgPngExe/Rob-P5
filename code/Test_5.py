import pandas as pd
import matplotlib.pyplot as plt
import numpy as np

threshold = 15
# ----------------------------------------
# Load CSV files
# ----------------------------------------

angle = pd.read_csv(fr"Files\Test5\Lap 4\Bottletop\angle_monitor.csv")
position = pd.read_csv(fr"Files\Test5\Lap 4\Bottletop\joint_states_position.csv")
velocity = pd.read_csv(fr"Files\Test5\Lap 4\Bottletop\joint_states_velocity.csv")
motor_command = pd.read_csv(fr"Files\Test5\Lap 4\Bottletop\motor_command.csv")
rms = pd.read_csv(fr"Files\Test5\Lap 4\Bottletop\rms_monitor.csv")

# ----------------------------------------
# Common start timestamp
# ----------------------------------------

# start_time = 1797236393.386
# end_time = start_time + 165


start_time = 600
end_time = start_time + 600
# Remove measurements before start
for df in [angle, position, velocity, motor_command, rms]:
    df.drop(
        df[df["elapsed time"] < start_time].index,
        inplace=True
    )
    df.drop(
            df[df["elapsed time"] > end_time].index,
            inplace=True
        )

# Convert timestamps to elapsed time
for df in [angle, position, velocity, motor_command, rms]:
    df["time"] = df["elapsed time"]

prom = 40

from scipy.signal import find_peaks

# Find positive peaks over 20 grader
positive_peaks, _ = find_peaks(angle["value"], height=threshold, prominence=prom)

# Find negative peaks under -20 grader
negative_peaks, _ = find_peaks(-angle["value"], height=threshold, prominence=prom)

print("Positive peaks:", len(positive_peaks))
print("Negative peaks:", len(negative_peaks))
print("Total peaks:", len(positive_peaks) + len(negative_peaks))



# ----------------------------------------
# Plot 1: Motor Command vs Motor Velocity
# ----------------------------------------

plt.figure(figsize=(12, 5))

plt.plot(
    motor_command["time"],
    motor_command["value"],
    linewidth=2,
    label="Motor command"
)

plt.plot(
    velocity["time"],
    velocity["value"],
    linewidth=2,
    label="Motor velocity"
)

# plt.plot(angle["time"],
#          angle["value"] * 3.14/180,
#          linewidth=2,
#          label="Forearm angle")

# plt.plot(position["time"],
#          position["value"],
#          linewidth=2,
#          label="Motor orientation")

plt.xlabel("Time [s]", fontsize=14)
plt.ylabel("Angular velocity [rad/s]", fontsize=14)
plt.title("Motor Command and Actual Velocity", fontsize=18)

plt.grid(True)
plt.legend(loc="upper right", fontsize=12)
plt.tick_params(axis="both", labelsize=12)

plt.tight_layout()


# ----------------------------------------
# Plot 2: Motor Position and Forearm Angle
# ----------------------------------------

fig, ax = plt.subplots(2, 1, figsize=(12, 7), sharex=True)

# Motor position
ax[0].plot(
    position["time"],
    position["value"],
    linewidth=2
)

ax[0].set_ylabel("Motor position [rad]", fontsize=14)
ax[0].set_title("Motor Position and Forearm Angle", fontsize=18)
ax[0].grid(True)
ax[0].tick_params(axis="both", labelsize=12)


# ----------------------------------------
# Forearm angle with peaks
# ----------------------------------------

ax[1].plot(
    angle["time"],
    angle["value"],
    linewidth=2,
    label="Forearm angle"
)

# Positive peaks (over 20°)
ax[1].scatter(
    angle["time"].iloc[positive_peaks],
    angle["value"].iloc[positive_peaks],
    color="red",
    s=60,
    zorder=5,
    label=f"Positive peaks ({len(positive_peaks)})"
)

# Negative peaks (under -20°)
ax[1].scatter(
    angle["time"].iloc[negative_peaks],
    angle["value"].iloc[negative_peaks],
    color="green",
    s=60,
    zorder=5,
    label=f"Negative peaks ({len(negative_peaks)})"
)

# Show values at positive peaks
for i in positive_peaks:
    ax[1].annotate(
        f'{angle["value"].iloc[i]:.1f}°',
        (angle["time"].iloc[i], angle["value"].iloc[i]),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center",
        fontsize=10,
        color="red"
    )

# Show values at negative peaks
for i in negative_peaks:
    ax[1].annotate(
        f'{angle["value"].iloc[i]:.1f}°',
        (angle["time"].iloc[i], angle["value"].iloc[i]),
        xytext=(0, -15),
        textcoords="offset points",
        ha="center",
        fontsize=10,
        color="green"
    )

# Threshold lines
ax[1].axhline(20, color="red", linestyle="--", alpha=0.5)
ax[1].axhline(-20, color="green", linestyle="--", alpha=0.5)

ax[1].set_xlabel("Time [s]", fontsize=14)
ax[1].set_ylabel("Forearm angle [°]", fontsize=14)
ax[1].grid(True)
#ax[1].legend(loc="upper right", fontsize=11)
ax[1].tick_params(axis="both", labelsize=12)


plt.tight_layout()


# ----------------------------------------
# Show plots
# ----------------------------------------

# ----------------------------------------
# Plot 3: Forearm Angle with Peaks
# ----------------------------------------

fig2, ax2 = plt.subplots(figsize=(12, 5))

# Forearm angle
ax2.plot(
    angle["time"],
    angle["value"],
    linewidth=2,
    color="blue",
    label="Forearm angle"
)

# Positive peaks
ax2.scatter(
    angle["time"].iloc[positive_peaks],
    angle["value"].iloc[positive_peaks],
    color="red",
    s=60,
    zorder=5,
    label=f"Positive peaks ({len(positive_peaks)})"
)

# Negative peaks
ax2.scatter(
    angle["time"].iloc[negative_peaks],
    angle["value"].iloc[negative_peaks],
    color="green",
    s=60,
    zorder=5,
    label=f"Negative peaks ({len(negative_peaks)})"
)

# Show positive peak values
for i in positive_peaks:
    ax2.annotate(
        f'{angle["value"].iloc[i]:.1f}°',
        (angle["time"].iloc[i], angle["value"].iloc[i]),
        xytext=(0, 10),
        textcoords="offset points",
        ha="center",
        fontsize=10,
        color="red"
    )

# Show negative peak values
for i in negative_peaks:
    ax2.annotate(
        f'{angle["value"].iloc[i]:.1f}°',
        (angle["time"].iloc[i], angle["value"].iloc[i]),
        xytext=(0, -15),
        textcoords="offset points",
        ha="center",
        fontsize=10,
        color="green"
    )

# Threshold lines
ax2.axhline(threshold, color="red", linestyle="--", alpha=0.5)
ax2.axhline(-threshold, color="green", linestyle="--", alpha=0.5)

# Formatting
ax2.set_xlabel("Time [s]", fontsize=14)
ax2.set_ylabel("Forearm angle [°]", fontsize=14)
ax2.set_title("Forearm Angle with Peaks", fontsize=18)

ax2.grid(True)
ax2.legend(loc="upper right", fontsize=11)
ax2.tick_params(axis="both", labelsize=12)

# ax2.set_xlim(0, 165)

plt.tight_layout()

plt.show()

positive_values = angle["value"].iloc[positive_peaks]
negative_values = angle["value"].iloc[negative_peaks]

print(f"Positive peaks mean: {np.mean(positive_values):.3f} pm {np.std(positive_values):.3f}" )
print(f"Negative peaks mean: {np.mean(negative_values):.3f} pm {np.std(negative_values):.3f}" )