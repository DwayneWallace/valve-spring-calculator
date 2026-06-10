import numpy as np
import matplotlib.pyplot as plt


CAM_TYPES = {
    "hyd_flat": {
        "name": "Hydraulic Flat Tappet",
        "fullness": 1.10,
        "ramp_softness": 1.35,
    },

    "solid_flat": {
        "name": "Solid Flat Tappet",
        "fullness": 1.25,
        "ramp_softness": 1.25,
    },

    "hyd_roller": {
        "name": "Hydraulic Roller",
        "fullness": 1.80,
        "ramp_softness": 1.05,
    },

    "solid_roller": {
        "name": "Solid Roller",
        "fullness": 2.20,
        "ramp_softness": 0.95,
    },
}

DEFAULT_PRESETS = {
    "mild_chevy_350": {
        "name": "Mild Chevy 350 hydraulic flat tappet test",
        "cam_type": "hyd_flat",
        "intake_lift": 0.477,
        "exhaust_lift": 0.480,
        "intake_duration": 268,
        "exhaust_duration": 280,
        "intake_centerline": 106,
        "lsa": 110,
        "max_rpm": 5800,
        "intake_moving_mass_g": 145,
        "exhaust_moving_mass_g": 150,
        "safety_factor": 1.30,
    }
}

def choose_cam_type():
    """
    Lets the user choose cam type by number instead of typing the key.
    """

    cam_keys = list(CAM_TYPES.keys())

    print("Available cam profiles:")
    for index, key in enumerate(cam_keys, start=1):
        print(f"  {index}. {CAM_TYPES[key]['name']}")

    choice = input("\nChoose cam type number: ").strip()

    try:
        choice_index = int(choice) - 1
        if 0 <= choice_index < len(cam_keys):
            return cam_keys[choice_index]
    except ValueError:
        pass

    print("Invalid choice. Defaulting to hydraulic flat tappet.")
    return "hyd_flat"


def input_with_default(prompt, default_value, value_type=float):
    """
    Lets the user press Enter to accept a default value.
    """

    user_input = input(f"{prompt} [{default_value}]: ").strip()

    if user_input == "":
        return default_value

    return value_type(user_input)

def smootherstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x**3 * (10 - 15*x + 6*x**2)


def signed_720_distance(degree, centerline):
    return ((degree - centerline + 360) % 720) - 360


def normalized_cam_lift(distance_from_center, duration, cam_type):
    half_duration = duration / 2.0

    if abs(distance_from_center) >= half_duration:
        return 0.0

    cam = CAM_TYPES[cam_type]

    # x = 0 at seat, x = 1 at max lift
    x = 1.0 - abs(distance_from_center) / half_duration

    # Cam-family ramp behavior
    x = x ** cam["ramp_softness"]

    s = smootherstep(x)

    # Cam-family lobe fullness
    y = 1.0 - (1.0 - s) ** cam["fullness"]

    return y


def valve_lift_at_degree(degree, centerline, duration, max_lift, cam_type):
    distance = signed_720_distance(degree, centerline)
    return max_lift * normalized_cam_lift(distance, duration, cam_type)


def calculate_acceleration(lift_curve, degrees, rpm):
    """
    Calculates valve acceleration from lift curve.

    lift_curve is in inches.
    degrees are crankshaft degrees.
    rpm is engine speed.

    Output:
        acceleration in inches / second^2
    """

    crank_deg_per_second = rpm * 360.0 / 60.0

    # First derivative:
    # valve velocity in inches per crank degree
    velocity_per_degree = np.gradient(lift_curve, degrees)

    # Second derivative:
    # valve acceleration in inches per crank degree^2
    acceleration_per_degree_squared = np.gradient(velocity_per_degree, degrees)

    # Convert from per-degree^2 to per-second^2
    acceleration_in_per_s2 = acceleration_per_degree_squared * crank_deg_per_second**2

    return acceleration_in_per_s2


def generate_cam_data(
    cam_type="hyd_flat",
    intake_lift=0.500,
    exhaust_lift=0.500,
    intake_duration=280,
    exhaust_duration=286,
    intake_centerline=108,
    lsa=110,
    max_rpm=6500,
    intake_moving_mass_g=150,
    exhaust_moving_mass_g=150,
    safety_factor=1.5,
    resolution=0.75,
):
    degrees = np.arange(0, 720 + resolution, resolution)

    intake_center_720 = 360 + intake_centerline

    exhaust_centerline_btdc = 2 * lsa - intake_centerline
    exhaust_center_720 = 360 - exhaust_centerline_btdc

    intake_lift_curve = np.array([
        valve_lift_at_degree(
            degree=d,
            centerline=intake_center_720,
            duration=intake_duration,
            max_lift=intake_lift,
            cam_type=cam_type,
        )
        for d in degrees
    ])

    exhaust_lift_curve = np.array([
        valve_lift_at_degree(
            degree=d,
            centerline=exhaust_center_720,
            duration=exhaust_duration,
            max_lift=exhaust_lift,
            cam_type=cam_type,
        )
        for d in degrees
    ])

    intake_accel = calculate_acceleration(
        lift_curve=intake_lift_curve,
        degrees=degrees,
        rpm=max_rpm,
    )

    exhaust_accel = calculate_acceleration(
        lift_curve=exhaust_lift_curve,
        degrees=degrees,
        rpm=max_rpm,
    )

    # We only care about positive closing/control force demand.
    # Negative acceleration means the valve is being slowed/reversed in the other direction.
    intake_required_force = calculate_inertia_force(
        acceleration_in_s2=np.maximum(-intake_accel, 0),
        moving_mass_g=intake_moving_mass_g,
        safety_factor=safety_factor,
    )

    exhaust_required_force = calculate_inertia_force(
        acceleration_in_s2=np.maximum(-exhaust_accel, 0),
        moving_mass_g=exhaust_moving_mass_g,
        safety_factor=safety_factor,
    )

    best_spring = find_best_spring(
        intake_lift_curve=intake_lift_curve,
        exhaust_lift_curve=exhaust_lift_curve,
        intake_required_force=intake_required_force,
        exhaust_required_force=exhaust_required_force,
        min_seat_pressure=80,
        max_seat_pressure=500,
        min_rate=100,
        max_rate=2000,
        seat_step=5,
        rate_step=5,
        safety_margin_lbf=5,
    )

    if best_spring is None:
        raise ValueError("No valid spring found. Increase the spring search range.")

    seat_pressure_lbf = best_spring["seat_pressure_lbf"]
    spring_rate_lbf_per_in = best_spring["spring_rate_lbf_per_in"]

    intake_spring_force = calculate_spring_force(
        lift_curve=intake_lift_curve,
        seat_pressure_lbf=seat_pressure_lbf,
        spring_rate_lbf_per_in=spring_rate_lbf_per_in,
    )

    exhaust_spring_force = calculate_spring_force(
        lift_curve=exhaust_lift_curve,
        seat_pressure_lbf=seat_pressure_lbf,
        spring_rate_lbf_per_in=spring_rate_lbf_per_in,
    )

    return {
        "degrees": degrees,
        "intake_lift": intake_lift_curve,
        "exhaust_lift": exhaust_lift_curve,
        "intake_accel": intake_accel,
        "exhaust_accel": exhaust_accel,
        "intake_required_force": intake_required_force,
        "exhaust_required_force": exhaust_required_force,
        "intake_center_720": intake_center_720,
        "exhaust_center_720": exhaust_center_720,
        "exhaust_centerline_btdc": exhaust_centerline_btdc,
        "max_rpm": max_rpm,
        "intake_moving_mass_g": intake_moving_mass_g,
        "exhaust_moving_mass_g": exhaust_moving_mass_g,
        "safety_factor": safety_factor,
        "best_spring": best_spring,
        "seat_pressure_lbf": seat_pressure_lbf,
        "spring_rate_lbf_per_in": spring_rate_lbf_per_in,
        "intake_spring_force": intake_spring_force,
        "exhaust_spring_force": exhaust_spring_force,
        "intake_open_pressure_lbf": best_spring["intake_open_pressure_lbf"],
        "exhaust_open_pressure_lbf": best_spring["exhaust_open_pressure_lbf"],
    }

def calculate_inertia_force(acceleration_in_s2, moving_mass_g, safety_factor=1.0):
    """
    Calculates required force from valve acceleration.

    acceleration_in_s2:
        valve acceleration in inches / second^2

    moving_mass_g:
        effective moving valvetrain mass in grams.
        This should include valve, retainer, locks, part of spring,
        and effective pushrod/rocker/lifter mass if applicable.

    safety_factor:
        multiplier added to required force.
        Example: 1.3 to 1.5 is a reasonable starting range.

    Output:
        force in pounds-force.
    """

    grams_per_lbm = 453.59237
    gravity_in_s2 = 386.0886

    mass_lbm = moving_mass_g / grams_per_lbm

    force_lbf = mass_lbm * acceleration_in_s2 / gravity_in_s2

    return force_lbf * safety_factor

def calculate_spring_force(lift_curve, seat_pressure_lbf, spring_rate_lbf_per_in):
    """
    Calculates spring force from valve lift.

    spring force = seat pressure + spring rate * valve lift
    """

    return seat_pressure_lbf + spring_rate_lbf_per_in * lift_curve

def round_up_to_step(value, step):
    return np.ceil(value / step) * step


def find_best_spring(
    intake_lift_curve,
    exhaust_lift_curve,
    intake_required_force,
    exhaust_required_force,
    min_seat_pressure=80,
    max_seat_pressure=500,
    min_rate=100,
    max_rate=2000,
    seat_step=5,
    rate_step=5,
    safety_margin_lbf=5,
    min_lift_for_rate_calc=0.001,
):
    """
    Finds the most efficient linear spring much faster than brute force.

    Instead of trying every seat pressure and every spring rate, this function
    loops through seat pressures only. For each seat pressure, it calculates
    the minimum spring rate required to keep spring force above the required
    force curve.

    Required condition:
        seat pressure + spring rate * lift >= required force + safety margin

    Solved for spring rate:
        spring rate >= (required force + safety margin - seat pressure) / lift
    """

    best = None

    seat_values = np.arange(
        min_seat_pressure,
        max_seat_pressure + seat_step,
        seat_step,
    )

    # Combine intake and exhaust into one requirement set
    lift_all = np.concatenate([intake_lift_curve, exhaust_lift_curve])
    required_all = np.concatenate([intake_required_force, exhaust_required_force])

    # Do not divide by zero or near-zero lift
    active = lift_all > min_lift_for_rate_calc

    active_lift = lift_all[active]
    active_required = required_all[active] + safety_margin_lbf

    for seat_pressure in seat_values:
        required_rate_at_each_point = (active_required - seat_pressure) / active_lift

        needed_rate = np.max(required_rate_at_each_point)
        needed_rate = max(needed_rate, min_rate)

        spring_rate = round_up_to_step(needed_rate, rate_step)

        if spring_rate > max_rate:
            continue

        intake_spring_force = calculate_spring_force(
            lift_curve=intake_lift_curve,
            seat_pressure_lbf=seat_pressure,
            spring_rate_lbf_per_in=spring_rate,
        )

        exhaust_spring_force = calculate_spring_force(
            lift_curve=exhaust_lift_curve,
            seat_pressure_lbf=seat_pressure,
            spring_rate_lbf_per_in=spring_rate,
        )

        intake_ok = np.all(
            intake_spring_force >= intake_required_force + safety_margin_lbf
        )

        exhaust_ok = np.all(
            exhaust_spring_force >= exhaust_required_force + safety_margin_lbf
        )

        if not intake_ok or not exhaust_ok:
            continue

        intake_open_pressure = seat_pressure + spring_rate * np.max(intake_lift_curve)
        exhaust_open_pressure = seat_pressure + spring_rate * np.max(exhaust_lift_curve)

        average_intake_force = np.mean(intake_spring_force[intake_lift_curve > 0])
        average_exhaust_force = np.mean(exhaust_spring_force[exhaust_lift_curve > 0])
        average_force = (average_intake_force + average_exhaust_force) / 2

        candidate = {
            "seat_pressure_lbf": seat_pressure,
            "spring_rate_lbf_per_in": spring_rate,
            "intake_open_pressure_lbf": intake_open_pressure,
            "exhaust_open_pressure_lbf": exhaust_open_pressure,
            "max_open_pressure_lbf": max(
                intake_open_pressure,
                exhaust_open_pressure,
            ),
            "average_force_lbf": average_force,
            "score": average_force,
        }

        if best is None or candidate["score"] < best["score"]:
            best = candidate

    return best


def plot_cam_profile(data, cam_type):
    degrees = data["degrees"]

    fig, axs = plt.subplots(
        3,
        1,
        figsize=(14, 11),
        sharex=True,
        gridspec_kw={"height_ratios": [2, 1, 1]},
    )

    # --------------------------------------------------------
    # Top graph: valve lift
    # --------------------------------------------------------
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

    # --------------------------------------------------------
    # Middle graph: valve acceleration
    # --------------------------------------------------------
    axs[1].plot(degrees, data["intake_accel"], label="Intake Acceleration")
    axs[1].plot(degrees, data["exhaust_accel"], label="Exhaust Acceleration")

    axs[1].axhline(0, linewidth=0.8)
    axs[1].set_title(f"Valve Acceleration at {data['max_rpm']:.0f} RPM")
    axs[1].set_ylabel("Acceleration, in/s²")
    axs[1].grid(True)
    axs[1].legend()

    # --------------------------------------------------------
    # Bottom graph: required force
    # --------------------------------------------------------
        # --------------------------------------------------------
    # Bottom graph: required force vs spring force
    # --------------------------------------------------------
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

    # Stroke reference lines
    for ax in axs:
        for x in [0, 180, 360, 540, 720]:
            ax.axvline(x, linestyle="--", linewidth=0.8)

        ax.set_xlim(0, 720)

    plt.tight_layout()
    plt.show()


def print_cam_summary(
    data,
    cam_type,
    intake_lift,
    exhaust_lift,
    intake_duration,
    exhaust_duration,
    intake_centerline,
    lsa,
):
    print()
    print("CAMSHAFT PROFILE SUMMARY")
    print("-" * 45)
    print(f"Cam type:                         {CAM_TYPES[cam_type]['name']}")
    print(f"Target RPM:                       {data['max_rpm']:.0f} rpm")
    print(f"Intake lift:                      {intake_lift:.3f} in")
    print(f"Exhaust lift:                     {exhaust_lift:.3f} in")
    print(f"Intake duration:                  {intake_duration:.1f} crank deg")
    print(f"Exhaust duration:                 {exhaust_duration:.1f} crank deg")
    print(f"Intake centerline:                {intake_centerline:.1f} deg ATDC")
    print(f"LSA:                              {lsa:.1f} deg")
    print(f"Calculated exhaust centerline:    {data['exhaust_centerline_btdc']:.1f} deg BTDC")
    print(f"Intake lobe center on 720 graph:  {data['intake_center_720']:.1f} deg")
    print(f"Exhaust lobe center on 720 graph: {data['exhaust_center_720']:.1f} deg")

    print()
    print("MAX ACCELERATION")
    print("-" * 45)
    print(f"Max intake accel:                 {np.max(data['intake_accel']):.0f} in/s²")
    print(f"Min intake accel:                 {np.min(data['intake_accel']):.0f} in/s²")
    print(f"Max exhaust accel:                {np.max(data['exhaust_accel']):.0f} in/s²")
    print(f"Min exhaust accel:                {np.min(data['exhaust_accel']):.0f} in/s²")
    print()


if __name__ == "__main__":

    preset = DEFAULT_PRESETS["mild_chevy_350"]

    print()
    print("DEFAULT TEST PRESET")
    print("-" * 45)
    print(preset["name"])
    print("Press Enter on each input to use the default value.")
    print()

    use_preset_cam = input(
        f"Use preset cam type: {CAM_TYPES[preset['cam_type']]['name']}? y/n [y]: "
    ).strip().lower()

    if use_preset_cam in ["", "y", "yes"]:
        cam_type = preset["cam_type"]
    else:
        cam_type = choose_cam_type()

    intake_lift = input_with_default(
        "Intake valve lift, inches",
        preset["intake_lift"],
    )

    exhaust_lift = input_with_default(
        "Exhaust valve lift, inches",
        preset["exhaust_lift"],
    )

    intake_duration = input_with_default(
        "Intake duration, crank degrees",
        preset["intake_duration"],
    )

    exhaust_duration = input_with_default(
        "Exhaust duration, crank degrees",
        preset["exhaust_duration"],
    )

    intake_centerline = input_with_default(
        "Intake centerline, degrees ATDC",
        preset["intake_centerline"],
    )

    lsa = input_with_default(
        "Lobe separation angle, degrees",
        preset["lsa"],
    )

    max_rpm = input_with_default(
        "Max RPM",
        preset["max_rpm"],
    )

    intake_moving_mass_g = input_with_default(
        "Intake moving valvetrain mass, grams",
        preset["intake_moving_mass_g"],
    )

    exhaust_moving_mass_g = input_with_default(
        "Exhaust moving valvetrain mass, grams",
        preset["exhaust_moving_mass_g"],
    )

    safety_factor = input_with_default(
        "Safety factor",
        preset["safety_factor"],
    )

    data = generate_cam_data(
        cam_type=cam_type,
        intake_lift=intake_lift,
        exhaust_lift=exhaust_lift,
        intake_duration=intake_duration,
        exhaust_duration=exhaust_duration,
        intake_centerline=intake_centerline,
        lsa=lsa,
        max_rpm=max_rpm,
        intake_moving_mass_g=intake_moving_mass_g,
        exhaust_moving_mass_g=exhaust_moving_mass_g,
        safety_factor=safety_factor,
    )

    print_cam_summary(
        data=data,
        cam_type=cam_type,
        intake_lift=intake_lift,
        exhaust_lift=exhaust_lift,
        intake_duration=intake_duration,
        exhaust_duration=exhaust_duration,
        intake_centerline=intake_centerline,
        lsa=lsa,
    )

    print()
    print("REQUIRED FORCE FROM VALVE ACCELERATION")
    print("-" * 45)
    print(f"Intake moving mass:               {data['intake_moving_mass_g']:.1f} g")
    print(f"Exhaust moving mass:              {data['exhaust_moving_mass_g']:.1f} g")
    print(f"Safety factor:                    {data['safety_factor']:.2f}")
    print(f"Max intake required force:        {np.max(data['intake_required_force']):.1f} lb")
    print(f"Max exhaust required force:       {np.max(data['exhaust_required_force']):.1f} lb")

    print()
    print("BEST SPRING FOUND")
    print("-" * 45)
    print(f"Seat pressure:                    {data['seat_pressure_lbf']:.1f} lb")
    print(f"Spring rate:                      {data['spring_rate_lbf_per_in']:.1f} lb/in")
    print(f"Intake open pressure:             {data['intake_open_pressure_lbf']:.1f} lb")
    print(f"Exhaust open pressure:            {data['exhaust_open_pressure_lbf']:.1f} lb")
    print(f"Average spring force score:       {data['best_spring']['average_force_lbf']:.1f} lb")

    plot_cam_profile(data, cam_type)