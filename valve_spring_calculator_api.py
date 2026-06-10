import base64
import io
import json
import sys

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from valve_spring_calculator import generate_cam_data, CAM_TYPES


def to_float(value, default):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def to_string(value, default):
    if value is None:
        return default
    return str(value)


def make_plot_image(data, cam_type):
    degrees = data["degrees"]

    fig, axs = plt.subplots(
        3,
        1,
        figsize=(14, 11),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1, 1]},
    )

    axs[0].plot(degrees, data["intake_lift"], label="Intake Valve Lift")
    axs[0].plot(degrees, data["exhaust_lift"], label="Exhaust Valve Lift")

    axs[0].axvline(
        data["intake_center_720"],
        linestyle=":",
        linewidth=1.2,
        label="Intake Centerline",
    )

    axs[0].axvline(
        data["exhaust_center_720"],
        linestyle=":",
        linewidth=1.2,
        label="Exhaust Centerline",
    )

    axs[0].set_title(f"Valve Lift Profile - {CAM_TYPES[cam_type]['name']}")
    axs[0].set_ylabel("Valve Lift, inches")
    axs[0].set_ylim(bottom=0)
    axs[0].grid(True)
    axs[0].legend()

    axs[1].plot(degrees, data["intake_accel"], label="Intake Acceleration")
    axs[1].plot(degrees, data["exhaust_accel"], label="Exhaust Acceleration")

    axs[1].axhline(0, linewidth=0.8)
    axs[1].set_title(f"Valve Acceleration at {data['max_rpm']:.0f} RPM")
    axs[1].set_ylabel("Acceleration, in/s²")
    axs[1].grid(True)
    axs[1].legend()

    axs[2].plot(
        degrees,
        data["intake_required_force"],
        label="Intake Required Force",
    )

    axs[2].plot(
        degrees,
        data["exhaust_required_force"],
        label="Exhaust Required Force",
    )

    axs[2].plot(
        degrees,
        data["intake_spring_force"],
        linestyle="--",
        label="Intake Spring Force",
    )

    axs[2].plot(
        degrees,
        data["exhaust_spring_force"],
        linestyle="--",
        label="Exhaust Spring Force",
    )

    axs[2].set_title("Required Force vs Spring Force")
    axs[2].set_xlabel("Crankshaft Degrees")
    axs[2].set_ylabel("Force, lbf")
    axs[2].set_ylim(bottom=0)
    axs[2].grid(True)
    axs[2].legend()

    for ax in axs:
        for x in [0, 180, 360, 540, 720]:
            ax.axvline(x, linestyle="--", linewidth=0.8)

        ax.set_xlim(0, 720)

    plt.tight_layout()

    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=130)
    plt.close(fig)

    buffer.seek(0)
    encoded = base64.b64encode(buffer.read()).decode("utf-8")

    return f"data:image/png;base64,{encoded}"


def main():
    try:
        raw_input = sys.stdin.read()
        payload = json.loads(raw_input)

        data = generate_cam_data(
            cam_type=to_string(payload.get("cam_type"), "hyd_flat"),
            intake_lift=to_float(payload.get("intake_lift"), 0.500),
            exhaust_lift=to_float(payload.get("exhaust_lift"), 0.500),
            intake_duration=to_float(payload.get("intake_duration"), 280),
            exhaust_duration=to_float(payload.get("exhaust_duration"), 286),
            intake_centerline=to_float(payload.get("intake_centerline"), 108),
            lsa=to_float(payload.get("lsa"), 110),
            max_rpm=to_float(payload.get("max_rpm"), 6500),
            intake_moving_mass_g=to_float(payload.get("intake_moving_mass_g"), 150),
            exhaust_moving_mass_g=to_float(payload.get("exhaust_moving_mass_g"), 150),
            safety_factor=to_float(payload.get("safety_factor"), 1.5),
        )

        cam_type = to_string(payload.get("cam_type"), "hyd_flat")
        plot_image = make_plot_image(data, cam_type)

        # Downsample graph points so the website does not receive thousands of points.
        step = max(1, len(data["degrees"]) // 300)

        points = []
        for i in range(0, len(data["degrees"]), step):
            points.append({
                "degree": float(data["degrees"][i]),
                "intake_lift": float(data["intake_lift"][i]),
                "exhaust_lift": float(data["exhaust_lift"][i]),
                "intake_accel": float(data["intake_accel"][i]),
                "exhaust_accel": float(data["exhaust_accel"][i]),
                "intake_required_force": float(data["intake_required_force"][i]),
                "exhaust_required_force": float(data["exhaust_required_force"][i]),
                "intake_spring_force": float(data["intake_spring_force"][i]),
                "exhaust_spring_force": float(data["exhaust_spring_force"][i]),
            })

        result = {
            "inputs": {
                "cam_type": payload.get("cam_type", "hyd_flat"),
                "intake_lift": payload.get("intake_lift", 0.500),
                "exhaust_lift": payload.get("exhaust_lift", 0.500),
                "intake_duration": payload.get("intake_duration", 280),
                "exhaust_duration": payload.get("exhaust_duration", 286),
                "intake_centerline": payload.get("intake_centerline", 108),
                "lsa": payload.get("lsa", 110),
                "max_rpm": payload.get("max_rpm", 6500),
                "intake_moving_mass_g": payload.get("intake_moving_mass_g", 150),
                "exhaust_moving_mass_g": payload.get("exhaust_moving_mass_g", 150),
                "safety_factor": payload.get("safety_factor", 1.5),
            },
            "summary": {
                "intake_center_720": float(data["intake_center_720"]),
                "exhaust_center_720": float(data["exhaust_center_720"]),
                "exhaust_centerline_btdc": float(data["exhaust_centerline_btdc"]),
                "max_intake_required_force": float(np.max(data["intake_required_force"])),
                "max_exhaust_required_force": float(np.max(data["exhaust_required_force"])),
                "seat_pressure_lbf": float(data["seat_pressure_lbf"]),
                "spring_rate_lbf_per_in": float(data["spring_rate_lbf_per_in"]),
                "intake_open_pressure_lbf": float(data["intake_open_pressure_lbf"]),
                "exhaust_open_pressure_lbf": float(data["exhaust_open_pressure_lbf"]),
                "average_spring_force_lbf": float(data["best_spring"]["average_force_lbf"]),
            },
            "points": points,
            "plot_image": plot_image,
        }

        print(json.dumps(result))

    except Exception as error:
        print(json.dumps({
            "error": str(error)
        }))
        sys.exit(1)


if __name__ == "__main__":
    main()