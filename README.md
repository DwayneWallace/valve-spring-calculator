# Valve Spring Calculator

## Overview

This project is a Python-based engineering calculator for estimating the valve spring pressure and spring rate needed to control a valvetrain at a target engine speed.

The calculator takes camshaft and valvetrain inputs such as valve lift, duration, lobe separation angle, intake centerline, RPM, moving mass, and safety factor. It generates intake and exhaust valve lift curves, calculates valve acceleration, estimates the required spring force from valvetrain inertia, and searches for a spring that can control both the intake and exhaust valves.

## Current Purpose

The calculator is meant to answer this basic question:

**How much valve spring force is required to keep the valvetrain controlled at a given RPM?**

It is not intended to be a final professional camshaft or spring design tool. It is a working engineering calculator that estimates the relationship between:

* Camshaft profile
* Valve lift
* Valve acceleration
* Valvetrain moving mass
* Required spring force
* Seat pressure
* Spring rate
* Open pressure

The current version is most useful for comparing spring requirements and understanding how changes in cam specs, RPM, and moving mass affect the spring force needed.

## Main Inputs

The calculator uses the following main inputs:

* Cam type
* Intake valve lift
* Exhaust valve lift
* Intake duration
* Exhaust duration
* Intake centerline
* Lobe separation angle
* Maximum RPM
* Intake moving valvetrain mass
* Exhaust moving valvetrain mass
* Safety factor

The included default preset is a mild Chevy 350 hydraulic flat tappet test setup.

## Cam Profile Model

The calculator uses a generated cam profile rather than a measured lobe file.

Each cam type has two tuning values:

* `fullness`
* `ramp_softness`

These values change the shape of the normalized lift curve to approximate different cam families.

The current cam types are:

* Hydraulic flat tappet
* Solid flat tappet
* Hydraulic roller
* Solid roller

The cam profile starts by calculating the distance between the current crankshaft degree and the lobe centerline. If that distance is outside half of the cam duration, valve lift is zero.

Inside the duration window, the calculator normalizes the cam position from 0 to 1, where:

* 0 means the valve is on the seat
* 1 means the valve is at maximum lift

The normalized cam position is then shaped using a smootherstep curve.

## Smootherstep Function

The smootherstep function is used to create a smooth lift curve:

```python
x**3 * (10 - 15*x + 6*x**2)
```

This function is useful because it creates a curve with smooth transitions at the start and end. That helps avoid sharp corners in the lift curve, which would create unrealistic velocity and acceleration spikes.

In this calculator, smootherstep is used as the base curve for normalized valve lift.

## Valve Lift Calculation

Valve lift is calculated from the normalized cam lift and the maximum valve lift:

```text
valve lift = maximum lift × normalized cam lift
```

The calculator generates separate lift curves for the intake and exhaust valves.

The intake lobe center is placed on a 720-degree engine cycle using:

```text
intake center on 720 graph = 360 + intake centerline
```

The exhaust centerline is calculated from lobe separation angle and intake centerline:

```text
exhaust centerline BTDC = 2 × LSA - intake centerline
```

Then the exhaust lobe center is placed on the 720-degree graph using:

```text
exhaust center on 720 graph = 360 - exhaust centerline BTDC
```

This allows the calculator to graph intake and exhaust valve motion across a full four-stroke 720-degree cycle.

## Velocity and Acceleration

The calculator calculates acceleration numerically from the valve lift curve.

First, it calculates the rate of change of lift with respect to crankshaft degrees:

```text
velocity per degree = change in lift / change in crank degrees
```

Then it calculates the second derivative:

```text
acceleration per degree² = change in velocity per degree / change in crank degrees
```

Since the curve is originally based on crankshaft degrees, the acceleration must be converted into acceleration per second.

Crankshaft speed in degrees per second is:

```text
crank degrees per second = RPM × 360 / 60
```

Then acceleration is converted to inches per second squared:

```text
acceleration in/s² = acceleration per degree² × (crank degrees per second)²
```

This gives valve acceleration in:

```text
inches / second²
```

## Why Negative Acceleration Matters

The calculator focuses on the negative acceleration part of the valve motion.

In simple terms, the spring is most important when the valve needs to be slowed down, reversed, or kept following the cam profile. When the valve acceleration becomes negative, the valvetrain inertia is trying to keep the valve moving, and the spring must provide enough force to maintain control.

The calculator uses:

```text
required acceleration = max(-acceleration, 0)
```

This means:

* If acceleration is positive, required control force is treated as zero.
* If acceleration is negative, the calculator uses the magnitude of that negative acceleration.

This focuses the spring force calculation on the part of the motion where the spring is needed to control the moving mass.

## Inertia Force Calculation

The basic force relationship is:

```text
force = mass × acceleration
```

Because the calculator uses English units for force output, the moving mass is converted from grams to pound-mass.

The conversion used is:

```text
mass lbm = moving mass grams / 453.59237
```

Acceleration is in inches per second squared. To convert the inertia result into pounds-force, the calculator divides by standard gravity in inches per second squared:

```text
gravity = 386.0886 in/s²
```

The force calculation becomes:

```text
force lbf = mass lbm × acceleration in/s² / 386.0886
```

Then a safety factor is applied:

```text
required force = force lbf × safety factor
```

The safety factor gives extra margin above the theoretical inertial force.

## Spring Force Calculation

The calculator assumes a linear valve spring.

Spring force is calculated as:

```text
spring force = seat pressure + spring rate × valve lift
```

Where:

* Seat pressure is in pounds-force
* Spring rate is in pounds per inch
* Valve lift is in inches

For example, if a spring has:

```text
seat pressure = 120 lb
spring rate = 350 lb/in
valve lift = 0.500 in
```

Then open pressure is:

```text
open pressure = 120 + 350 × 0.500
open pressure = 295 lb
```

The calculator applies this same spring equation across the full intake and exhaust lift curves.

## Spring Search Method

The calculator searches for the most efficient linear spring that satisfies the required force curve.

It tests many combinations of:

* Seat pressure
* Spring rate

For each candidate spring, it calculates the spring force across the full intake and exhaust lift curves.

A candidate spring is accepted only if:

```text
spring force >= required force + safety margin
```

This must be true at every point in the intake and exhaust curves.

If the spring is too weak at any point, it is rejected.

## Spring Optimization

The calculator does not simply choose the strongest spring. Instead, it tries to find an efficient spring.

For every valid spring candidate, it calculates:

* Intake open pressure
* Exhaust open pressure
* Maximum open pressure
* Average intake spring force
* Average exhaust spring force
* Average spring force score

The current scoring method is based on average spring force:

```text
score = average spring force
```

The spring with the lowest score that still controls both valves is selected as the best spring.

This means the calculator tries to find the lowest-force spring that still provides enough control margin.

## Graph Outputs

The calculator creates three graphs.

### Valve Lift Profile

The first graph shows intake and exhaust valve lift across the 720-degree engine cycle.

It also marks the intake and exhaust lobe centerlines.

### Valve Acceleration

The second graph shows intake and exhaust valve acceleration at the target RPM.

This graph helps show where the valve motion creates high acceleration loads.

### Required Force vs Spring Force

The third graph compares:

* Intake required force
* Exhaust required force
* Intake spring force
* Exhaust spring force

This is the main graph used to see whether the spring force stays above the required force.

## Important Assumptions

This calculator currently uses several simplifying assumptions.

### Generated Cam Profiles

The cam profiles are estimated from mathematical curves. They are not measured lobe profiles from real camshaft data.

### Linear Valve Springs

The calculator assumes the spring rate is linear. It does not currently model beehive springs, dual springs, progressive behavior, coil bind, or spring surge.

### Effective Moving Mass

The moving mass input must represent the effective mass being controlled by the spring. This may include:

* Valve
* Retainer
* Locks
* A portion of the spring
* Effective rocker mass
* Effective pushrod mass
* Effective lifter mass

The result is only as good as the moving mass estimate.

### No Valvetrain Flex

The current model does not include pushrod flex, rocker arm deflection, lifter behavior, hydraulic lifter pump-up, lash, or dynamic spring behavior.

### No Jerk Limit

The current model calculates acceleration, but it does not yet directly limit or analyze jerk. Jerk is the rate of change of acceleration and is important for real camshaft and valvetrain design.

## Current Limitations

The current version should be treated as an engineering estimate, not a final spring recommendation.

Future improvements may include:

* More accurate cam profile models
* Real measured cam lobe data input
* Separate intake and exhaust spring recommendations
* Rocker ratio support
* Coil bind check
* Installed height
* Retainer-to-seal clearance
* Spring mass contribution
* Valve float margin
* Jerk calculation
* Web-based interactive version
* JSON input/output mode for website integration

## Running the Script

Install the required Python packages:

```bash
pip install numpy matplotlib
```

Run the script:

```bash
python valve_spring_calculator.py
```

The script will prompt for camshaft and valvetrain values. Pressing Enter uses the default preset values.

## Default Test Preset

The included default preset is a mild Chevy 350 hydraulic flat tappet test profile.

It includes:

* Hydraulic flat tappet cam type
* Intake lift: 0.477 in
* Exhaust lift: 0.480 in
* Intake duration: 268 degrees
* Exhaust duration: 280 degrees
* Intake centerline: 106 degrees ATDC
* LSA: 110 degrees
* Max RPM: 5800
* Intake moving mass: 145 g
* Exhaust moving mass: 150 g
* Safety factor: 1.30

This preset is used as a starting point for testing the calculator behavior.

## Summary

This calculator estimates valve spring requirements by generating a valve lift curve, calculating acceleration from that curve, converting negative acceleration into required inertia force, and searching for the lowest average-force spring that keeps spring force above the required force curve.

The main idea is to choose a spring that provides enough control force only where it is needed, instead of simply choosing a very heavy spring everywhere.
