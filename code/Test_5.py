import pandas as pd
import matplotlib.pyplot as plt


# ----------------------------------------
# Load CSV files
# ----------------------------------------

angle = pd.read_csv(fr"Files\Test5\Lap 3\bottle bottom\angle_monitor.csv")
position = pd.read_csv(fr"Files\Test5\Lap 3\bottle bottom\joint_states_pos.csv")
velocity = pd.read_csv(fr"Files\Test5\Lap 3\bottle bottom\joint_states_vel.csv")
motor_command = pd.read_csv(fr"Files\Test5\Lap 3\bottle bottom\motor_command.csv")
rms = pd.read_csv(fr"Files\Test5\Lap 3\bottle bottom\rms.csv")

# ----------------------------------------
# Common start timestamp
# ----------------------------------------

start_time = 1797236393.386

# Remove measurements before start
for df in [angle, position, velocity, motor_command, rms]:
    df.drop(
        df[df["timestamp"] < start_time].index,
        inplace=True
    )

# Convert timestamps to elapsed time
for df in [angle, position, velocity, motor_command, rms]:
    df["time"] = df["timestamp"] - start_time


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


# Forearm angle
ax[1].plot(
    angle["time"],
    angle["value"],
    linewidth=2
)

ax[1].set_xlabel("Time [s]", fontsize=14)
ax[1].set_ylabel("Forearm angle [°]", fontsize=14)
ax[1].grid(True)
ax[1].tick_params(axis="both", labelsize=12)

plt.tight_layout()


# ----------------------------------------
# Show plots
# ----------------------------------------

plt.show()
