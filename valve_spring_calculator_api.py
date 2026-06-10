import json
import sys
import numpy as np

from valve_spring_calculator import generate_cam_data


def to_float(value, default):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def to_string(value, default):
    if value is None:
        return default
    return str(value)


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
        }

        print(json.dumps(result))

    except Exception as error:
        print(json.dumps({
            "error": str(error)
        }))
        sys.exit(1)


if __name__ == "__main__":
    main()