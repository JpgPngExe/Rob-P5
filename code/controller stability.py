import pandas as pd
import matplotlib.pyplot as plt

# ----------------------------------------
# Load CSV files
# ----------------------------------------

angle = pd.read_csv(fr"Files\Test5\Lap 5\Performance\angle_monitor.csv")
position = pd.read_csv(fr"Files\Test5\Lap 5\Performance\joint_states_position.csv")
velocity = pd.read_csv(fr"Files\Test5\Lap 5\Performance\joint_states_velocity.csv")
motor_command = pd.read_csv(fr"Files\Test5\Lap 5\Performance\motor_command.csv")
rms = pd.read_csv(fr"Files\Test5\Lap 5\Performance\RMS_monitor.csv")
classification = pd.read_csv(fr"Files\Test5\Lap 5\Performance\classification.csv")


# ----------------------------------------
# Find common start and end time
# ----------------------------------------

dfs = [angle, position, velocity, motor_command, rms, classification]

# Original start time
original_start_time = 1797236393.386

# Find latest starting timestamp
# start_time = max(
#     original_start_time,
#     max(df["timestamp"].min() for df in dfs)
# ) + 8
start_time = 90 + 75+22
# Find earliest ending timestamp
end_time = min(df["elapsed time"].max() for df in dfs)
end_time = start_time + 5
if start_time >= end_time:
    raise ValueError("Datasættene har ikke et fælles tidsinterval.")


# ----------------------------------------
# Remove measurements outside time interval
# ----------------------------------------

for df in dfs:

    df.drop(
        df[
            (df["elapsed time"] < start_time) |
            (df["elapsed time"] > end_time)
        ].index,
        inplace=True
    )

    # Convert timestamps to elapsed time
    df["time"] = df["elapsed time"] - start_time


print(f"Start time: {start_time}")
print(f"End time: {end_time}")
print(f"Duration: {end_time - start_time:.2f} seconds")


# ----------------------------------------
# Plot data
# ----------------------------------------

fig, axs = plt.subplots(
    6, 1,
    figsize=(12, 12),
    sharex=True,
    constrained_layout=True
)


# RMS
axs[0].plot(
    rms["time"],
    rms["value"],
    linewidth=2,
    label="Muscle Intensity",
    color="red"
)

axs[0].legend()   
axs[0].set_ylabel("[RMS]", fontsize=14)
axs[0].grid(True)


# Movement classification
axs[1].plot(
    classification["time"],
    classification["value"],
    linewidth=2,
    label="Movement classification",
    color="orange"
)

axs[1].legend()
axs[1].set_ylabel("[Class]", fontsize=14)
axs[1].grid(True)


# Motor command
axs[2].plot(
    motor_command["time"],
    motor_command["value"],
    linewidth=2,
    label="Motor command",
    color="blue"
)

axs[2].legend()
axs[2].grid(True)
axs[2].set_ylabel("[Rad/s]", fontsize=14)



# Motor velocity
axs[3].plot(
    velocity["time"],
    velocity["value"],
    linewidth=2,
    label="Motor velocity",
    color="green"
)

axs[3].legend()
axs[3].grid(True)
axs[3].set_ylabel("[Rad/s]", fontsize=14)



# Forearm angle
axs[4].plot(
    angle["time"],
    angle["value"],
    linewidth=2,
    label="Forearm angle",
    color="#0072B2"
)

axs[4].legend()
axs[4].grid(True)
axs[4].set_ylabel("[Deg]", fontsize=14)


# motor position
axs[5].plot(
    position["time"],
    position["value"],
    linewidth=2,
    label="Motor position",
    color="black"
)

axs[5].legend()
axs[5].set_ylabel("[Rad]", fontsize=14)
axs[5].grid(True)



# ----------------------------------------
# Common x-axis
# ----------------------------------------

for ax in axs:
    ax.set_xlim(0, end_time - start_time)
    ax.tick_params(axis='both', labelsize=14)
    ax.xaxis.label.set_size(16)
    ax.yaxis.label.set_size(16)
    ax.legend(loc='upper right', fontsize=12)

axs[5].set_xlabel("Time [s]")
axs[0].set_title("System Response", fontsize=16)
plt.tight_layout()



fig, axs = plt.subplots(
    2, 1,
    figsize=(12, 12),
    sharex=True,
    constrained_layout=True
)


# RMS
axs[0].plot(
    rms["time"],
    rms["value"],
    linewidth=2,
    label="Muscle Intensity",
    color="red"
)

axs[0].legend()   
axs[0].set_ylabel("[RMS]", fontsize=14)
axs[0].grid(True)

# Motor command
axs[0].plot(
    motor_command["time"],
    motor_command["value"] * 20,
    linewidth=2,
    label="Motor command",
    color="blue"
)

axs[0].legend()
axs[0].grid(True)
axs[0].set_ylabel("[Rad/s]", fontsize=14)



plt.show()

print(fr"Max: {max(angle["value"])}")
print(fr"Min: {min(angle["value"])}")



print(rms["value"].mean() / motor_command["value"].mean())
